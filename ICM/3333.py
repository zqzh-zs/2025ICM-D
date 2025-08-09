import numpy as np

def fuzzy_evaluation():
    # 定义权重向量
    weights = np.array([0.4, 0.3, 0.15, 0.15])

    # 定义二级指标权重（假设均匀分布）
    weights_B1 = np.array([0.2, 0.1, 0.1])
    weights_B2 = np.array([0.1, 0.1, 0.1])
    weights_B3 = np.array([0.15, 0.15])
    weights_B4 = np.array([0.1, 0.05])

    # 定义模糊评分矩阵
    # 行对应指标，列对应项目（修桥、轨道优化、步行优化、公路优化）
    fuzzy_scores = np.array([
        [1, 0.8, 0.6, 0.4],  # 通勤时间减少
        [0.8, 0.6, 0.6, 0.4],  # 安全性改善
        [1, 0.8, 0.6, 0.6],  # 便利性和覆盖范围
        [1, 0.8, 0.8, 0.6],  # 对企业和物流的影响
        [0.8, 1, 0.6, 0.4],  # 对旅游业的促进作用
        [0.8, 1, 0.6, 0.6],  # 对通勤者的好处
        [0.4, 0.6, 0.8, 1],  # 施工期间的交通影响
        [0.6, 0.8, 1, 0.6],  # 对社区日常生活的干扰
        [0.8, 0.6, 0.4, 0.6],  # 机动车与非机动车干扰
        [0.6, 0.8, 0.4, 0.6],  # 非机动车与行人干扰
    ])

    # 计算各一级指标的得分
    scores_B1 = weights_B1 @ fuzzy_scores[:3]
    scores_B2 = weights_B2 @ fuzzy_scores[3:6]
    scores_B3 = weights_B3 @ fuzzy_scores[6:8]
    scores_B4 = weights_B4 @ fuzzy_scores[8:]

    # 合并一级指标得分
    all_scores = np.array([scores_B1, scores_B2, scores_B3, scores_B4])

    # 综合得分计算
    final_scores = weights @ all_scores

    # 输出结果
    project_names = ["修桥-公交体系", "轨道优化", "步行优化", "公路优化"]
    for i, score in enumerate(final_scores):
        print(f"项目: {project_names[i]}, 综合得分: {score:.2f}")

    # 推荐最优项目
    best_project_index = np.argmax(final_scores)
    print(f"推荐项目: {project_names[best_project_index]}")

if __name__ == "__main__":
    fuzzy_evaluation()
