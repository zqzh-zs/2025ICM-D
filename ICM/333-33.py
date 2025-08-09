import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

# 原始权重
base_weights = np.array([0.4, 0.3, 0.15, 0.15])
base_weights_B1 = np.array([0.2, 0.1, 0.1])
base_weights_B2 = np.array([0.1, 0.1, 0.1])
base_weights_B3 = np.array([0.15, 0.15])
base_weights_B4 = np.array([0.1, 0.05])

# 原始模糊评分矩阵
base_fuzzy_scores = np.array([
    [1, 0.8, 0.6, 0.4],
    [0.8, 0.6, 0.6, 0.4],
    [1, 0.8, 0.6, 0.6],
    [1, 0.8, 0.8, 0.6],
    [0.8, 1, 0.6, 0.4],
    [0.8, 1, 0.6, 0.6],
    [0.4, 0.6, 0.8, 1],
    [0.6, 0.8, 1, 0.6],
    [0.8, 0.6, 0.4, 0.6],
    [0.6, 0.8, 0.4, 0.6],
])

# 计算最终得分的函数
def calculate_scores(weights, weights_B1, weights_B2, weights_B3, weights_B4, fuzzy_scores):
    scores_B1 = weights_B1 @ fuzzy_scores[:3]
    scores_B2 = weights_B2 @ fuzzy_scores[3:6]
    scores_B3 = weights_B3 @ fuzzy_scores[6:8]
    scores_B4 = weights_B4 @ fuzzy_scores[8:]
    all_scores = np.array([scores_B1, scores_B2, scores_B3, scores_B4])
    final_scores = weights @ all_scores
    return final_scores

# 生成3D曲面数据
x = np.linspace(0.35, 0.45, 10)  # 第一个标准的权重范围
y = np.linspace(0.25, 0.35, 10)  # 第二个标准的权重范围
X, Y = np.meshgrid(x, y)

# 创建数组存储每个项目的最终得分
Z1 = np.zeros_like(X)
Z2 = np.zeros_like(X)
Z3 = np.zeros_like(X)
Z4 = np.zeros_like(X)

# 计算每个权重组合对应的最终得分
for i in range(len(x)):
    for j in range(len(y)):
        modified_weights = np.array([x[i], y[j], 0.15, 0.15])
        modified_weights = modified_weights / modified_weights.sum()  # 重新归一化
        final_scores = calculate_scores(modified_weights, base_weights_B1, base_weights_B2, base_weights_B3,
                                        base_weights_B4, base_fuzzy_scores)

        # 存储每个项目的最终得分
        Z1[i, j] = final_scores[0]
        Z2[i, j] = final_scores[1]
        Z3[i, j] = final_scores[2]
        Z4[i, j] = final_scores[3]

# 绘制所有四个项目的3D曲面图
fig = plt.figure(figsize=(14, 10))
ax = fig.add_subplot(111, projection='3d')

# 为每个项目绘制透明效果的曲面
surf1 = ax.plot_surface(X, Y, Z1, cmap='viridis', alpha=0.7, edgecolor='k')
surf2 = ax.plot_surface(X, Y, Z2, cmap='plasma', alpha=0.7, edgecolor='k')
surf3 = ax.plot_surface(X, Y, Z3, cmap='inferno', alpha=0.7, edgecolor='k')
surf4 = ax.plot_surface(X, Y, Z4, cmap='magma', alpha=0.7, edgecolor='k')

# 设置标题和标签，调整字体大小
ax.set_title("Sensitivity Analysis for Four Projects", fontsize=16, pad=20)
ax.set_xlabel("Weight for Criterion 1", fontsize=12)
ax.set_ylabel("Weight for Criterion 2", fontsize=12)
ax.set_zlabel("Final Score", fontsize=12)

# 改善网格外观
ax.grid(True, linestyle='--', linewidth=0.5)

# 调整刻度标签的可读性
ax.tick_params(axis='both', which='major', labelsize=10)

# 调整布局，增加空间
plt.subplots_adjust(right=1)

# 为每个曲面添加颜色条，并调整间距
fig.colorbar(surf1, ax=ax, shrink=0.5, aspect=10, label='Final Score for Project 1', pad=0.05)
fig.colorbar(surf2, ax=ax, shrink=0.5, aspect=10, label='Final Score for Project 2', pad=0.05)
fig.colorbar(surf3, ax=ax, shrink=0.5, aspect=10, label='Final Score for Project 3', pad=0.05)
fig.colorbar(surf4, ax=ax, shrink=0.5, aspect=10, label='Final Score for Project 4', pad=0.05)

# 调整布局，增加颜色条和图像之间的空间
plt.tight_layout()

# 保存图像
plt.savefig("Sensitivity_Analysis_3D_Four_Projects_Updated.png", dpi=300)

# 显示图像
plt.show()