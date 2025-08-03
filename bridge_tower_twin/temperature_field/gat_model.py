import torch.nn.functional as F
from torch_geometric.nn import GATv2Conv, MessagePassing
from torch import nn
import torch


class PhysicsGuidedGNN(nn.Module):
    def __init__(
            self,
            input_dim=5,  # 温度(1) + 坐标(3) + 风速(1)
            hidden_dim=252,  # 隐藏层维度
            output_dim=1,  # 输出维度: 温度
            num_layers=3,  # GNN层数
            dropout=0.1,
            physics_weight=0.3  # 物理损失权重
    ):
        super(PhysicsGuidedGNN, self).__init__()

        # 特征归一化层
        # self.input_norm = nn.BatchNorm1d(input_dim)

        # 节点特征编码器
        self.node_encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.GELU(),  # 使用GELU激活函数
            nn.LayerNorm(hidden_dim),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim),  # 额外的线性层增加深度
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
            nn.Dropout(dropout)
        )

        # GNN层 - 使用GAT以关注不同邻居的重要性
        self.gnn_layers = nn.ModuleList()
        self.bn_layers = nn.ModuleList()

        for i in range(num_layers):
            self.gnn_layers.append(GATv2Conv(
                hidden_dim,
                hidden_dim // 12,  # 每个注意力头的输出维度
                heads=12,  # 多头注意力
                dropout=dropout
            ))
            self.bn_layers.append(nn.BatchNorm1d(hidden_dim))

        # 物理约束层 - 处理热传导方程
        self.physics_layer = HeatConductionLayer(hidden_dim)

        # 预测层
        self.output_layer = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.LayerNorm(hidden_dim // 2),
            nn.Linear(hidden_dim // 2, output_dim)
        )

        self.physics_weight = physics_weight
        self.activation = nn.GELU()  # 使用GELU激活函数

    def forward(self, x, edge_index, node_coords, known_mask=None):
        """
        前向传播，返回温度预测和物理损失

        参数:
            x: 节点特征 [num_nodes, input_dim]
            edge_index: 边索引 [2, num_edges]
            node_coords: 节点坐标 [num_nodes, 3]
            known_mask: 已知温度的节点掩码 [num_nodes]

        返回:
            temp_pred: 预测温度 [num_nodes, 1]
            physics_loss: 物理约束损失
        """
        # 特征归一化
        # x = self.input_norm(x)

        # 节点特征编码
        h = self.node_encoder(x)

        # 应用GNN层
        for i, (conv, bn) in enumerate(zip(self.gnn_layers, self.bn_layers)):
            # 第一层保存初始特征用于残差连接
            if i == 0:
                h_res = h

            h_new = conv(h, edge_index)
            h_new = bn(h_new)
            h_new = self.activation(h_new)

            # 残差连接 - 每两层一个残差连接
            if i % 2 == 0 and i > 0:
                h_new = h_new + h_res
                h_res = h_new  # 更新残差连接

            h = h_new

        # 计算物理约束损失
        physics_loss = self.physics_layer(h, edge_index, node_coords)

        # 预测温度
        temp_pred = self.output_layer(h)

        # 对已知节点使用实际温度
        if known_mask is not None:
            temp_pred[known_mask] = x[known_mask, 0].unsqueeze(1)

        return temp_pred, physics_loss


class HeatConductionLayer(MessagePassing):
    """
        实现热传导方程的物理约束层
        热传导方程: ∂T/∂t = α∇²T，其中α是热扩散系数
        在稳态条件下: ∇²T = 0 (拉普拉斯算子应用于温度场应为0)
        """

    def __init__(self, hidden_dim):
        super(HeatConductionLayer, self).__init__(aggr='add')
        # 热力学特性预测网络
        self.thermal_mlp = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.GELU(),
            nn.LayerNorm(hidden_dim),
            nn.Linear(hidden_dim, 1)  # 热导率预测
        )

        # 距离权重计算网络
        self.distance_mlp = nn.Sequential(
            nn.Linear(1, 16),
            nn.GELU(),
            nn.Linear(16, 1),
            nn.Sigmoid()
        )

    def forward(self, x, edge_index, node_coords):
        """
        计算物理约束损失
        """
        # 获取节点嵌入的热力学特性表示
        thermal_repr = self.thermal_mlp(x)

        # 计算邻居节点的拉普拉斯(近似热扩散)
        laplacian = self.propagate(edge_index, x=thermal_repr, node_coords=node_coords)

        # 计算物理约束损失 - 拉普拉斯应接近于0
        physics_loss = torch.mean(laplacian ** 2)

        # 添加额外的平滑度约束 - 相邻节点温度应该平滑变化
        row, col = edge_index
        temp_diff = torch.abs(thermal_repr[row] - thermal_repr[col])
        smoothness_loss = torch.mean(temp_diff ** 2)

        # 组合物理损失
        total_physics_loss = physics_loss + 0.2 * smoothness_loss

        return total_physics_loss

    def message(self, x_i, x_j, node_coords_i, node_coords_j):
        # 计算节点间距离
        dist = torch.sqrt(torch.sum((node_coords_i - node_coords_j) ** 2, dim=1)).view(-1, 1)

        # 通过MLP学习更好的距离权重
        weight = self.distance_mlp(dist)

        # 加权温度差 - 实现热传导机制
        weighted_diff = weight * (x_j - x_i)

        return weighted_diff


def physics_guided_loss(pred, target, physics_loss, known_mask, lambda_physics=0.3):
    """
        结合数据损失和物理损失的损失函数

        参数:
            pred: 预测温度
            target: 目标温度
            physics_loss: 物理约束损失
            known_mask: 已知节点掩码
            lambda_physics: 物理损失权重
        """
    # 数据损失 - 仅在未知节点上计算
    data_loss = F.mse_loss(pred[~known_mask], target[~known_mask])

    # 总损失 = 数据损失 + 物理损失权重 * 物理损失
    total_loss = data_loss + lambda_physics * physics_loss

    return total_loss, data_loss, lambda_physics * physics_loss
