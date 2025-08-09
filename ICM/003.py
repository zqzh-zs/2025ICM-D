from pulp import LpVariable, LpProblem, lpSum, LpMaximize
import numpy as np
from tqdm import tqdm

# 定义问题
model = LpProblem("Station_Location_Optimization", LpMaximize)

# 假设我们有 n 个节点和 m 个候选站点
nodes_dict = {0: "A", 1: "B", 2: "C", 3: "D"}  # 示例节点字典
selected_stations = {0: "S1", 1: "S2", 2: "S3"}  # 示例站点字典
n_nodes = len(nodes_dict)
n_sites = len(selected_stations)

# 定义需求强度
demand_intensity = {0: 10, 1: 20, 2: 15, 3: 5}  # 示例需求强度d
uncovered_nodes = demand_intensity.keys()
max_sites = 2  # 站点数量上限

# 定义变量
x = {(i, j): LpVariable(f"x_{i}_{j}", cat="Binary") for i in range(n_nodes) for j in range(n_sites)}
y = {j: LpVariable(f"y_{j}", cat="Binary") for j in range(n_sites)}

# 目标函数：最大化需求强度的总覆盖
model += lpSum(demand_intensity[node] * x[node, j] for node in uncovered_nodes for j in range(n_sites) if node in demand_intensity), "Maximize Coverage"

# 约束1：每个节点的覆盖需求，根据需求强度动态设置覆盖需求
for i in tqdm(range(n_nodes), desc="Adding coverage constraints"):
    demand_intensity_value = demand_intensity[i]
    alpha_value = 0.9 if demand_intensity_value >= np.percentile(list(demand_intensity.values()), 75) else 0.7
    model += lpSum(x[i, j] for j in range(n_sites)) >= alpha_value, f"Cover_{i}"

# 约束2：预算约束：站点总数不超过上限
model += lpSum(y[j] for j in range(n_sites)) <= max_sites, "Budget Limit"

# 求解模型
model.solve()

# 输出结果
for j in range(n_sites):
    print(f"站点 {selected_stations[j]} 是否被选中: {y[j].varValue}")
for i in range(n_nodes):
    for j in range(n_sites):
        print(f"节点 {nodes_dict[i]} 是否由站点 {selected_stations[j]} 覆盖: {x[i, j].varValue}")
