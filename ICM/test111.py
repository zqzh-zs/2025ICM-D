from pulp import LpVariable, LpProblem, lpSum, LpMaximize

# 定义测试数据
uncovered_nodes = [1, 2, 3, 4]
n_sites = 3
demand_intensity = {1: 5, 2: 10, 3: 7, 4: 3}  # 需求强度

# 创建变量 x[node, j]
x = LpVariable.dicts("X", [(node, j) for node in uncovered_nodes for j in range(n_sites)], cat="Binary")

# 创建优化模型
model = LpProblem("Test_LpSum", LpMaximize)

# 检查是否所有的 (node, j) 都在 x 中
missing_keys = [(node, j) for node in uncovered_nodes for j in range(n_sites) if (node, j) not in x]
if missing_keys:
    print("缺失的键:", missing_keys)
else:
    print("所有键都已正确初始化")

# 添加目标函数
model += lpSum(demand_intensity[node] * x[node, j] for node in uncovered_nodes for j in range(n_sites) if node in demand_intensity), "Maximize Coverage"

# 打印目标函数
print("目标函数:", model.objective)
