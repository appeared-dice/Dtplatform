import torch
import numpy as np
import os
from django.conf import settings
from .gat_model import PhysicsGuidedGNN

from numpy.core.multiarray import scalar

torch.serialization.add_safe_globals([scalar])


class TemperatureFieldPredictor:
    def __init__(self):
        self.model = None
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.normalization_params = None
        self.model_info = None
        self.metadata = None

    def load_model(self):
        # 模型文件路径
        model_path = os.path.join(settings.BASE_DIR, 'temperature_field/ml_models/gat_model.pt')

        try:
            # 加载完整的模型数据
            checkpoint = torch.load(model_path, map_location=self.device, weights_only=False)

            # 提取归一化参数
            if 'normalization_params' in checkpoint:
                self.normalization_params = checkpoint['normalization_params']
                print("成功加载归一化参数", checkpoint['normalization_params'])
            else:
                print("警告: 模型文件中没有归一化参数")

            # 提取模型信息
            if 'model_info' in checkpoint:
                self.model_info = checkpoint['model_info']
                print("成功加载模型信息")
            else:
                print("警告: 模型文件中没有模型信息")
                self.model_info = {
                    'input_dim': 5,
                    'hidden_dim': 252,
                    'output_dim': 1,
                    'num_layers': 3,
                    'dropout': 0.2,
                    'physics_weight': 0.2
                }

            # 提取元数据
            if 'metadata' in checkpoint:
                self.metadata = checkpoint['metadata']
                print("成功加载元数据")

            # 初始化模型
            self.model = PhysicsGuidedGNN(
                input_dim=self.model_info.get('input_dim', 5),
                hidden_dim=252,
                output_dim=self.model_info.get('output_dim', 1),
                num_layers=self.model_info.get('num_layers', 3),
                dropout=self.model_info.get('dropout', 0.2),
                physics_weight=self.model_info.get('physics_weight', 0.2)
            )

            # 加载模型权重
            if 'model_state_dict' in checkpoint:
                self.model.load_state_dict(checkpoint['model_state_dict'])
            else:
                self.model.load_state_dict(checkpoint)  # 假设checkpoint本身就是权重

            self.model.to(self.device)
            self.model.eval()  # 设置为评估模式
            print("温度场代理模型加载成功!")
            return True
        except Exception as e:
            print(f"加载模型失败: {e}")
            import traceback
            traceback.print_exc()
            self.model = None
            return False

    def normalize_input(self, temp_data, wind_speed):
        """
        归一化输入数据

        参数:
        temp_data: 温度数据
        wind_speed: 风速

        返回:
        归一化后的数据
        """
        if self.normalization_params is None:
            print("警告: 没有归一化参数，使用未归一化的数据")
            return temp_data, wind_speed

        # 温度归一化
        temp_mean = self.normalization_params.get('temp_mean', 0)
        temp_std = self.normalization_params.get('temp_std', 1)
        normalized_temp = (temp_data - temp_mean) / temp_std

        # 风速归一化
        wind_mean = self.normalization_params.get('wind_mean', 0)
        wind_std = self.normalization_params.get('wind_std', 1)
        normalized_wind = (wind_speed - wind_mean) / wind_std

        return normalized_temp, normalized_wind

    def denormalize_output(self, normalized_temp):
        """
        反归一化温度输出

        参数:
        normalized_temp: 归一化后的温度

        返回:
        原始温度
        """
        if self.normalization_params is None:
            print("警告: 没有归一化参数，返回未反归一化的数据")
            return normalized_temp

        temp_mean = self.normalization_params.get('temp_mean', 0)
        temp_std = self.normalization_params.get('temp_std', 1)

        return normalized_temp * temp_std + temp_mean

    def predict(self, sensor_data, wind_speed):
        """
        使用GNN模型预测完整温度场

        参数:
        sensor_data: 形状为(150,)的numpy数组，包含150个传感器点的温度读数
        wind_speed: 风速值

        返回:
        temperature_field: 形状为(13626,)的numpy数组，包含预测的完整温度场
        """
        if self.model is None:
            if not self.load_model():
                # 如果模型加载失败，返回模拟数据
                return np.random.uniform(20, 35, 13626)

        try:
            # 1. 获取所有节点的坐标
            all_coordinates = self.get_all_node_coordinates()
            # 2. 归一化输入数据
            norm_sensor_data, norm_wind_speed = self.normalize_input(
                sensor_data, wind_speed
            )

            # 3. 创建节点特征矩阵 [温度, x坐标, y坐标, z坐标, 风速]
            num_nodes = all_coordinates.shape[0]
            x = torch.zeros((num_nodes, 5), dtype=torch.float32, device=self.device)

            # 4. 填充节点特征
            # 归一化的坐标
            norm_all_coords = (all_coordinates - np.array(self.normalization_params.get('coords_mean', [0, 0, 0]))) / np.array(
                self.normalization_params.get('coords_std', [1, 1, 1]))
            x[:, 1:4] = torch.tensor(norm_all_coords, dtype=torch.float32, device=self.device)

            # 归一化的风速 (对所有节点相同)
            x[:, 4] = norm_wind_speed

            # 5. 设置已知温度节点
            sensor_indices = self.get_sensor_indices()
            known_mask = torch.zeros(num_nodes, dtype=torch.bool, device=self.device)
            known_mask[sensor_indices] = True

            # 归一化的温度值
            x[sensor_indices, 0] = torch.tensor(norm_sensor_data, dtype=torch.float32, device=self.device)

            # 6. 创建边索引
            edge_index = self.create_graph_edges(all_coordinates)

            # 7. 使用模型进行推理
            with torch.no_grad():
                # 获取预测温度和物理损失
                pred, _ = self.model(x, edge_index, x[:, 1:4], known_mask)

                # 组合预测结果 - 已知节点使用输入值，未知节点使用预测值
                temperature_field = x[:, 0].clone()
                temperature_field[~known_mask] = pred[~known_mask].squeeze()

                # 反归一化结果
                temperature_field = self.denormalize_output(temperature_field.cpu().numpy())

            return temperature_field
        except Exception as e:
            print(f"预测过程出错: {e}")
            import traceback
            traceback.print_exc()
            # 出错时返回模拟数据
            return np.random.uniform(20, 35, 13626)

    def get_all_node_coordinates(self):
        """获取所有节点的坐标"""
        # 如果从模型加载了元数据，直接使用
        if self.metadata and 'node_coords' in self.metadata:
            return self.metadata['node_coords'].cpu().numpy()

        # 尝试从文件加载
        try:
            coords_path = os.path.join(settings.BASE_DIR, 'temperature_field/ml_models/node_coordinates.npy')
            if os.path.exists(coords_path):
                return np.load(coords_path)
        except Exception as e:
            print(f"加载节点坐标失败: {e}")

        # 如果没有坐标信息，生成模拟数据
        print("警告: 使用模拟坐标数据")
        return np.random.uniform(-10, 10, (13626, 3))

    def get_sensor_indices(self):
        """获取传感器节点在所有节点中的索引"""
        # 如果从模型加载了元数据，直接使用
        if self.metadata and 'known_mask' in self.metadata:
            mask = self.metadata['known_mask']
            return torch.nonzero(mask).squeeze().to(self.device)

        # 尝试从文件加载
        try:
            indices_path = os.path.join(settings.BASE_DIR, 'temperature_field/ml_models/sensor_indices.npy')
            if os.path.exists(indices_path):
                return torch.tensor(np.load(indices_path), device=self.device)
        except Exception as e:
            print(f"加载传感器索引失败: {e}")

        # 如果没有索引信息，假设前150个节点是传感器节点
        print("警告: 使用模拟传感器索引")
        return torch.tensor(np.arange(150), device=self.device)

    def create_graph_edges(self, coordinates):
        """创建图的边索引"""
        # 如果从模型加载了元数据，直接使用
        if self.metadata and 'edge_index' in self.metadata:
            return self.metadata['edge_index'].to(self.device)

        # 尝试从文件加载
        try:
            edges_path = os.path.join(settings.BASE_DIR, 'temperature_field/ml_models/edge_index.pt')
            if os.path.exists(edges_path):
                return torch.load(edges_path, map_location=self.device)
        except Exception as e:
            print(f"加载边索引失败: {e}")

        # 如果没有边索引信息，创建简单的图结构
        print("警告: 创建模拟图结构")
        num_nodes = coordinates.shape[0]
        k = min(6, num_nodes - 1)  # 每个节点连接到最近的6个节点

        # 计算节点间距离并找出最近的k个邻居
        edge_index = []
        for i in range(num_nodes):
            # 计算当前节点与所有其他节点的距离
            dists = np.sum((coordinates - coordinates[i]) ** 2, axis=1)
            dists[i] = float('inf')  # 避免自连接

            # 找到最近的k个节点
            neighbors = np.argsort(dists)[:k]

            # 添加边（双向）
            for j in neighbors:
                edge_index.append([i, j])
                edge_index.append([j, i])  # 添加反向边

        edge_index = torch.tensor(edge_index, dtype=torch.long, device=self.device).t().contiguous()
        return edge_index


# 创建预测器实例，但不立即加载模型
predictor = TemperatureFieldPredictor()
