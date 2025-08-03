import torch
import pickle
import os
import numpy as np
from numpy.core.multiarray import scalar

# 将NumPy的scalar类型添加到安全全局变量列表，解决加载问题
torch.serialization.add_safe_globals([scalar])


def update_model_metadata():
    # 文件路径设置 - 请根据实际情况调整
    base_dir = "F:/DTplatform/bridge_tower_twin"
    preprocessed_data_path = os.path.join(base_dir, "temperature_field/ml_models/temperature_data_preprocessed.pkl")
    model_path = os.path.join(base_dir, "temperature_field/ml_models/gat_model.pt")

    print(f"正在从 {preprocessed_data_path} 加载预处理数据...")

    # 加载预处理数据
    try:
        with open(preprocessed_data_path, 'rb') as f:
            data = pickle.load(f)
        print("预处理数据加载成功！")

        # 提取所需的元数据
        node_coords = data['node_coords']
        known_mask = data['known_mask']
        edge_index = data['edge_index']
        sensor_node_ids = data['sensor_node_ids']
        node_id_to_idx = data['node_id_to_idx']

        print(f"成功提取元数据：")
        print(f"- 节点坐标形状: {node_coords.shape}")
        print(f"- 已知节点掩码形状: {known_mask.shape}")
        print(f"- 边索引形状: {edge_index.shape}")
        print(f"- 传感器节点数量: {len(sensor_node_ids)}")
        print(f"- 节点ID映射数量: {len(node_id_to_idx)}")
    except Exception as e:
        print(f"加载预处理数据失败: {e}")
        return

    print(f"\n正在加载模型文件: {model_path}")

    # 加载模型文件
    try:
        checkpoint = torch.load(model_path, map_location='cpu', weights_only=False)
        print("模型加载成功！")

        # 检查是否已有metadata
        if 'metadata' in checkpoint:
            print("模型已包含metadata，将进行更新")
            metadata = checkpoint['metadata']
        else:
            print("模型没有metadata，将创建新的metadata")
            metadata = {}

        # 更新metadata
        metadata.update({
            'node_coords': node_coords,
            'known_mask': known_mask,
            'edge_index': edge_index,
            'sensor_node_ids': sensor_node_ids,
            'node_id_to_idx': node_id_to_idx
        })

        # 更新checkpoint
        checkpoint['metadata'] = metadata
        checkpoint['normalization_params'] = {'temp_mean': 19.4908, 'temp_std': 9.6150, 'coords_mean': [-0.0018, 0.0051, 3.0000],
                                              'coords_std': [2.1330, 2.9637, 1.8311], 'wind_mean': 8.0178, 'wind_std': 4.0368}

        # 保存更新后的模型
        print(f"正在保存更新后的模型...")
        torch.save(checkpoint, model_path)
        print(f"模型已成功更新并保存到: {model_path}")

        # 验证保存是否成功
        try:
            test_load = torch.load(model_path, map_location='cpu', weights_only=False)
            if 'metadata' in test_load and 'node_coords' in test_load['metadata']:
                print("验证成功：metadata已正确保存到模型文件中")
                print(f"- 节点坐标形状: {test_load['metadata']['node_coords'].shape}")
            else:
                print("警告：验证失败，metadata可能未正确保存")
        except Exception as e:
            print(f"验证过程中出错: {e}")

    except Exception as e:
        print(f"加载或更新模型失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    update_model_metadata()
