import matplotlib.pyplot as plt
import pandas as pd
import networkx as nx
from shapely import wkt
import geopandas as gpd
import numpy as np

# 常量：需要移除的大桥标识
BRIDGE_REF = "I 695"

# ============================ 读取数据 ============================ #
def load_aadt(path):
    print("Loading AADT data...")
    """加载流量数据"""
    try:
        df = pd.read_csv(path, encoding='utf-8-sig')
        df.columns = df.columns.str.strip().str.lower().str.replace(r'[^\w]', '_', regex=True).str.replace(r'_+', '_', regex=True)

        column_mapping = {
            'node start': 'node_start',  # 映射 'node start' 为 'node_start'
            'node(s) end': 'node_s_end',  # 映射 'node(s) end' 为 'node_s_end'
            'aadt': 'aadt_current_',  # AADT 列名
            'lanes': 'number_of_lanes'  # 车道数列名
        }

        df_clean = df.rename(columns=column_mapping)

        def safe_int_conversion(value):
            """尝试转换为整数，如果失败则返回默认值0"""
            try:
                return int(''.join(filter(str.isdigit, str(value))))
            except ValueError:
                return 0

        df_clean['u'] = df_clean['node_start'].apply(safe_int_conversion)
        df_clean['v'] = df_clean['node_s_end'].apply(safe_int_conversion)

        df_clean = df_clean.query('u > 0 and v > 0')  # 过滤有效的节点数据
        return df_clean[['u', 'v', 'aadt_current_', 'number_of_lanes']].reset_index(drop=True)
    except Exception as e:
        print(f"错误: {e}")
        raise


# 使用时
aadt_data = load_aadt("MDOT_SHA_Annual_Average_Daily_Traffic_Baltimore.csv")

# 读取所有节点和边的数据
def read_edges_and_nodes(files):
    """读取多个 Excel 文件并返回合并后的 DataFrame"""
    return pd.concat([pd.read_excel(file) for file in files], ignore_index=True)


edges_all = read_edges_and_nodes(["edges_allNew.xlsx"])
edges_drive = read_edges_and_nodes(["edges_driveNew.xlsx"])
nodes_all = read_edges_and_nodes(["node_allNew.xlsx"])
nodes_drive = read_edges_and_nodes(["node_driveNew.xlsx"])

# 解析几何数据
def parse_geometry(dataframe, column='geometry'):
    """解析几何数据并转换为 Shapely 对象"""
    dataframe[column] = dataframe[column].apply(wkt.loads)
    return gpd.GeoDataFrame(dataframe, geometry=column)


gdf_edges_all = parse_geometry(edges_all)
gdf_edges_drive = parse_geometry(edges_drive)
gdf_nodes_all = parse_geometry(nodes_all)
gdf_nodes_drive = parse_geometry(nodes_drive)


# 确保坐标系统一致
def set_crs_to_4326(gdf):
    """设置 GeoDataFrame 的 CRS 为 EPSG:4326"""
    gdf.set_crs("EPSG:4326", allow_override=True, inplace=True)


set_crs_to_4326(gdf_edges_all)
set_crs_to_4326(gdf_edges_drive)
set_crs_to_4326(gdf_nodes_all)
set_crs_to_4326(gdf_nodes_drive)

# 执行空间连接
nodes_with_edges_all = gpd.sjoin(gdf_nodes_all, gdf_edges_all, how="left", predicate='intersects')
nodes_with_edges_drive = gpd.sjoin(gdf_nodes_drive, gdf_edges_drive, how="left", predicate='intersects')


# ============================ 网络构建 ============================ #
class EnhancedTrafficNetwork:
    def __init__(self):
        self.G = nx.DiGraph()
        self.edge_mapping = {}

    def build_network(self, nodes_gdf, edges_gdf, aadt_df):
        def build_network(self, nodes_gdf, edges_gdf, aadt_df):
            print("Building network...")
            # 添加节点，并确保 street_count 属性包含在结点属性中
            for _, row in nodes_gdf.iterrows():
                self.G.add_node(
                    row['osmid'],
                    pos=(row['geometry'].x, row['geometry'].y),
                    street_count=row.get('street_count', 0),  # 添加 street_count 属性
                    **row.drop(['geometry', 'osmid']).to_dict()
                )

        # 添加边并合并流量数据
        edges_merged = edges_gdf.merge(aadt_df, on=['u', 'v'], how='left', suffixes=('', '_aadt'))
        for _, row in edges_merged.iterrows():
            self.add_edge(row)

    def add_edge(self, row):
        """向图中添加边及其属性"""
        attrs = {
            'length': row['length'],
            'maxspeed': self._parse_speed(row['maxspeed']),
            'lanes': row.get('lanes', 1),
            'bridge': row.get('bridge', 'no'),
            'ref': row.get('ref', ''),
            'highway': row.get('highway', 'unknown')  # 添加 highway 属性
        }
        traffic_attrs = {
            'AADT': row.get('AADT', 0),
            'AADT_car': row.get('AADT Car', 0),
            'AADT_truck': row.get('AADT Light Truck', 0),
            'AADT_bus': row.get('AADT Bus', 0)
        }
        self.G.add_edge(row['u'], row['v'], **{**attrs, **traffic_attrs})
        self.edge_mapping[(row['u'], row['v'])] = traffic_attrs

    def _parse_speed(self, speed_str):
        """解析速度字符串"""
        try:
            if isinstance(speed_str, str):
                if '[' in speed_str:
                    return max(eval(speed_str))
                elif 'mph' in speed_str:
                    return float(speed_str.replace(' mph', '')) * 1.60934  # 转为km/h
            return float(speed_str)
        except:
            return 60  # 默认值

    def remove_bridge_edges(self):
        """移除大桥相关边"""
        edges_to_remove = [(u, v) for u, v, attrs in self.G.edges(data=True) if
                           attrs.get('ref') == BRIDGE_REF and attrs.get('bridge') == 'yes']
        self.G.remove_edges_from(edges_to_remove)
        return edges_to_remove


# 创建交通网络并构建
network = EnhancedTrafficNetwork()
network.build_network(gdf_nodes_all, gdf_edges_all, aadt_data)
edges_to_remove = network.remove_bridge_edges()

# 获取大桥相关的节点
start_nodes_b = [u for u, v in edges_to_remove]
end_nodes_b = [v for u, v in edges_to_remove]
bridge_nodes = set(start_nodes_b + end_nodes_b)
print(len(bridge_nodes))
print(bridge_nodes)

# ============================ 公交网络============================ #
import geopandas as gpd
from shapely.geometry import Point

# 加载数据
bus_routes = pd.read_excel("Bus_RoutesNew.xlsx")
bus_stops = pd.read_excel("bus_stopNew.xlsx")

# 清理列名并规范为小写
bus_stops.columns = bus_stops.columns.str.strip().str.lower()
bus_routes.columns = bus_routes.columns.str.strip().str.lower()

# 转换公交站点为 GeoDataFrame
bus_stops['geometry'] = bus_stops.apply(lambda row: Point(row['x'], row['y']), axis=1)
gdf_bus_stops = gpd.GeoDataFrame(bus_stops, geometry='geometry', crs="EPSG:4326")


class BusNetwork:
    def __init__(self):
        self.G_bus = nx.DiGraph()  # 使用有向图表示公交网络

    def build_bus_network(self, bus_routes_df, bus_stops_df):
        print("Building bus network...")

        # 添加公交站点
        for _, row in bus_stops_df.iterrows():
            try:
                stop_id = row['stop_id']
                self.G_bus.add_node(
                    stop_id,
                    pos=(row['x'], row['y']),
                    stop_name=row['stop_name'],
                    rider_on=row['rider_on'],
                    rider_off=row['rider_off'],
                    rider_total=row['rider_tota'],
                    shelter=row['shelter'],
                    county=row['county'],
                    routes_served=row['routes_ser'],
                    mode=row['mode']
                )
            except KeyError as e:
                print(f"Skipping row with missing column: {e}, row: {row}")
                continue

        # 为每条路线建立边
        for _, row in bus_routes_df.iterrows():
            route_name = row['route_name']
            route_type = row['route_type']
            shape_length = row['shape__length']

            # 获取所有服务该路线的站点
            route_stops = bus_stops_df[bus_stops_df['routes_ser'].str.contains(route_name, na=False)]

            # 按 stop_id 排序
            route_stops = route_stops.sort_values('stop_id')
            stops = route_stops['stop_id'].tolist()

            # 添加边：按顺序添加相邻站点之间的边
            for u, v in zip(stops[:-1], stops[1:]):
                if self.G_bus.has_node(u) and self.G_bus.has_node(v):
                    self.G_bus.add_edge(
                        u, v,
                        route_name=route_name,
                        route_type=route_type,
                        shape_length=shape_length
                    )

    def plot_network(self):
        print("Plotting bus network...")
        pos = {node: (data['pos'][0], data['pos'][1]) for node, data in self.G_bus.nodes(data=True)}
        plt.figure(figsize=(12, 8))
        nx.draw(
            self.G_bus, pos,
            node_size=20,
            edge_color="blue",
            width=2,  # 设置边的宽度
            with_labels=False,
            node_color="red"
        )
        plt.title("Bus Network Visualization")
        plt.show()


# 实例化并构建公交网络
bus_network = BusNetwork()
bus_network.build_bus_network(bus_routes, gdf_bus_stops)

# 可视化
bus_network.plot_network()


# ============================ 评估范围 ============================ #
import geopandas as gpd
from shapely.geometry import Point


# 计算欧几里得距离
def euclidean_distance(node1, node2):
    return np.sqrt((node1[0] - node2[0]) ** 2 + (node1[1] - node2[1]) ** 2)


def calculate_coverage_for_station(nodes, bus_station, max_distance):
    station_pos = bus_station['pos']
    covered_nodes = set()  # 使用集合避免重复
    for node, node_data in nodes.items():
        node_pos = node_data['pos']
        dist = euclidean_distance(station_pos, node_pos)
        if dist <= max_distance:
            covered_nodes.add(node)  # 添加到集合中

    # 返回覆盖的节点数量和覆盖的节点集合
    coverage = len(covered_nodes) / len(nodes)
    return coverage, covered_nodes


# 计算所有站点的总覆盖率
def calculate_total_coverage(nodes, bus_stops, max_distance):
    total_coverage = 0
    total_coverage_nodes = set()  # 使用集合来存储所有被覆盖的节点
    for stop_id, stop_data in bus_stops.items():
        x, covered_nodes = calculate_coverage_for_station(nodes, stop_data, max_distance)
        total_coverage_nodes.update(covered_nodes)  # 合并集合，避免重复
        total_coverage += len(covered_nodes)

    # 计算覆盖率
    coverage = len(total_coverage_nodes) / len(nodes)
    return coverage, total_coverage_nodes


# 标记覆盖盲区
def find_coverage_gaps(nodes, bus_stops, max_distance):
    covered_nodes = set()  # 使用集合存储所有被覆盖的节点
    for stop_id, stop_data in bus_stops.items():
        x,covered_for_station = calculate_coverage_for_station(nodes, stop_data, max_distance)
        covered_nodes.update(covered_for_station)  # 合并集合，避免重复

    # 找到没有被任何站点覆盖的节点
    uncovered_nodes = [node for node, node_data in nodes.items() if node not in covered_nodes]
    return uncovered_nodes


# 假设节点数据存储在gdf_nodes_all中，公交站点存储在gdf_bus_stops中
def create_node_dict(nodes_gdf):
    """从GeoDataFrame中提取节点数据"""
    node_dict = {}
    for _, row in nodes_gdf.iterrows():
        node_dict[row['osmid']] = {'pos': (row['geometry'].x, row['geometry'].y)}
    return node_dict


def create_bus_station_dict(bus_stops_df):
    """从公交站点数据中提取站点信息"""
    bus_stops_dict = {}
    for _, row in bus_stops_df.iterrows():
        bus_stops_dict[row['stop_id']] = {'pos': (row['x'], row['y'])}
    return bus_stops_dict


# 设置最大覆盖半径（1公里）
max_distance = 0.01  # 1公里对应的经纬度单位差

# 假设你的节点数据和公交站点数据如下：
nodes_dict = create_node_dict(gdf_nodes_all)
bus_stops_dict = create_bus_station_dict(gdf_bus_stops)

# 计算每个站点的覆盖率
for stop_id, stop_data in bus_stops_dict.items():
    coverage, covered_nodes = calculate_coverage_for_station(nodes_dict, stop_data, max_distance)
    print(f"Station {stop_id} covers {len(covered_nodes)} nodes, coverage: {coverage:.2f}")

# 计算所有站点的总覆盖率
total_coverage, total_coverage_nodes = calculate_total_coverage(nodes_dict, bus_stops_dict, max_distance)
#total_coverage = len(total_coverage_nodes)/len(nodes_dict)
print(f"Total coverage across all stations: {total_coverage:.2f}")

# 标记覆盖盲区
uncovered_nodes = find_coverage_gaps(nodes_dict, bus_stops_dict, max_distance)
print(f"Uncovered nodes: {uncovered_nodes}")


# ============================ 站点优化 ============================ #
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN
from sklearn.preprocessing import MinMaxScaler
from pulp import LpMaximize, LpProblem, LpVariable, lpSum


def calculate_ahp_weights(comparison_matrix):
    """
    计算 AHP 权重并检查一致性比率 (CR)。

    参数：
        comparison_matrix (numpy.ndarray): 成对比较矩阵

    返回：
        weights (numpy.ndarray): 每个指标的权重
        cr (float): 一致性比率
    """
    # 检查矩阵是否为正方形
    n = comparison_matrix.shape[0]
    if comparison_matrix.shape[0] != comparison_matrix.shape[1]:
        raise ValueError("成对比较矩阵必须是正方形矩阵")

    # 计算特征值和特征向量
    eigenvalues, eigenvectors = np.linalg.eig(comparison_matrix)
    max_eigenvalue = np.max(eigenvalues)
    max_eigenvector = eigenvectors[:, np.argmax(eigenvalues)].real
    weights = max_eigenvector / np.sum(max_eigenvector)  # 标准化权重

    # 一致性检查
    consistency_index = (max_eigenvalue - n) / (n - 1)

    # 随机一致性指标 (RI) 对照表
    random_index = {
        1: 0.00, 2: 0.00, 3: 0.58, 4: 0.90, 5: 1.12,
        6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49
    }

    # 计算一致性比率 (CR)
    ri = random_index.get(n, 1.49)  # 当 n > 10 时，RI 使用 1.49
    cr = consistency_index / ri if ri != 0 else 0

    return weights, cr


# 示例：影响因素的成对比较矩阵（交通流量、道路类型、路网复杂度）
comparison_matrix = np.array([
    [1, 3, 5],  # 交通流量
    [1 / 3, 1, 2],  # 道路类型
    [1 / 5, 1 / 2, 1]  # 路网复杂度
])

# 计算权重和一致性比率
weights, cr = calculate_ahp_weights(comparison_matrix)

# 输出结果
print("各影响因素的权重：", weights)
print("一致性比率 (CR)：", cr)

# 一致性比率检查
if cr < 0.1:
    print("一致性比率通过，一致性良好")
else:
    print("一致性比率未通过，请调整成对比较矩阵")


def normalize_node_attributes(graph, attribute):
    """
    对图中所有节点的指定属性进行最大最小标准化。
    """
    values = [data.get(attribute, 0) for _, data in graph.nodes(data=True)]
    min_val, max_val = min(values), max(values)

    for node, data in graph.nodes(data=True):
        raw_value = data.get(attribute, 0)
        normalized_value = (raw_value - min_val) / (max_val - min_val) if max_val > min_val else 0
        data[f"{attribute}_normalized"] = normalized_value

normalize_node_attributes(network.G, 'street_count')

def normalize_edge_attributes(graph, attribute):
    """
    对图中所有边的指定属性进行最大最小标准化。
    """
    values = [data.get(attribute, 0) for _, _, data in graph.edges(data=True)]
    min_val, max_val = min(values), max(values)

    for u, v, data in graph.edges(data=True):
        raw_value = data.get(attribute, 0)
        normalized_value = (raw_value - min_val) / (max_val - min_val) if max_val > min_val else 0
        data[f"{attribute}_normalized"] = normalized_value

normalize_edge_attributes(network.G, 'AADT')

def assign_highway_weights(graph):
    """
    给边的 'highway' 属性分配权重，并标准化。
    """
    highway_weights = {
        'motorway': 1.0,
        'primary': 0.8,
        'secondary': 0.6,
        'tertiary': 0.4,
        'residential': 0.2,
        'unknown': 0.1
    }
    for u, v, data in graph.edges(data=True):
        highway_type = data.get('highway', 'unknown')
        data['highway_weight'] = highway_weights.get(highway_type, 0.1)

assign_highway_weights(network.G)
normalize_edge_attributes(network.G, 'highway_weight')

def verify_node_normalization(graph, attribute):
    """
    验证节点的归一化属性是否正确。
    """
    normalized_attr = f"{attribute}_normalized"
    values = [data.get(normalized_attr, None) for _, data in graph.nodes(data=True)]

    # 检查值范围是否在 [0, 1] 内
    for value in values:
        if value is None:
            print(f"节点缺少归一化属性 '{normalized_attr}'")
            return False
        if value < 0 or value > 1:
            print(f"归一化属性超出范围: {value}")
            return False

    print(f"节点属性 '{normalized_attr}' 归一化验证成功！所有值均在 [0, 1] 范围内。")
    return True

def verify_edge_normalization(graph, attribute):
    """
    验证边的归一化属性是否正确。
    """
    normalized_attr = f"{attribute}_normalized"
    values = [data.get(normalized_attr, None) for _, _, data in graph.edges(data=True)]

    # 检查值范围是否在 [0, 1] 内
    for value in values:
        if value is None:
            print(f"边缺少归一化属性 '{normalized_attr}'")
            return False
        if value < 0 or value > 1:
            print(f"归一化属性超出范围: {value}")
            return False

    print(f"边属性 '{normalized_attr}' 归一化验证成功！所有值均在 [0, 1] 范围内。")
    return True


def validate_graph_normalization(graph):
    """
    综合验证节点和边的归一化属性是否正确。
    """
    print("验证节点属性归一化...")
    if not verify_node_normalization(graph, 'street_count'):
        print("节点属性归一化验证失败！")

    print("\n验证边属性归一化...")
    if not verify_edge_normalization(graph, 'AADT'):
        print("边属性 AADT 归一化验证失败！")
    if not verify_edge_normalization(graph, 'highway_weight'):
        print("边属性 highway_weight 归一化验证失败！")

    print("\n验证完成！")

validate_graph_normalization(network.G)

# ============================ 需求计算函数 ============================ #
import numpy as np
from pulp import LpMaximize, LpProblem, LpVariable, lpSum
from tqdm import tqdm  # 导入 tqdm 库


def compute_demand_intensity(
        graph, uncovered_nodes,
        street_count_weight, highway_weight, aadt_weight
):
    """
    计算未覆盖节点的需求强度（结合节点属性和边属性）来确定候选站点。

    参数：
    - graph: NetworkX 图对象
    - uncovered_nodes: 未覆盖节点列表
    - street_count_weight: AHP 分析得到的 street_count 权重
    - highway_weight: AHP 分析得到的 highway 权重
    - aadt_weight: AHP 分析得到的 AADT 权重

    返回：
    - demand_intensity_dict: 字典，键为未覆盖节点，值为其需求强度
    """
    demand_intensity_dict = {}

    # highway 类型及其对应的评分
    highway_scores = {
        "motorway": 1.0, "trunk": 0.8, "primary": 0.6,
        "secondary": 0.4, "tertiary": 0.2, "residential": 0.1
    }

    for node in uncovered_nodes:
        # 初始化需求强度
        demand_intensity = 0

        # 1. 计算节点属性 street_count 的加权值
        street_count = graph.nodes[node].get('street_count', 0)
        demand_intensity += street_count * street_count_weight

        # 2. 计算边属性 AADT 和 highway 的加权值
        edge_contributions = 0
        for neighbor in graph.neighbors(node):
            # 获取边上的属性值
            edge_data = graph.get_edge_data(node, neighbor)
            aadt = edge_data.get('AADT', 0)
            highway = edge_data.get('highway', 0)

            # 确保 aadt 是数值类型
            if isinstance(aadt, (list, np.ndarray)):
                aadt = np.sum(aadt)  # 如果是列表或数组，求和
            else:
                aadt = float(aadt)  # 转换为数值类型

            # 确保 highway 是有效类型，且可以找到对应的权重
            if isinstance(highway, str) and highway in highway_scores:
                highway_score = highway_scores[highway]
            else:
                highway_score = 0  # 如果 highway 属性无效，默认为 0

            # 计算边的贡献
            edge_contributions += aadt * aadt_weight + highway_score * highway_weight

        # 将边的贡献加入到需求强度中
        demand_intensity += edge_contributions

        # 保存到结果字典中
        demand_intensity_dict[node] = demand_intensity

    return demand_intensity_dict


def select_candidate_stations(demand_intensity_dict, max_sites=30):
    """
    根据需求强度选择候选站点，按需求强度降序排序，选择前 max_sites 个节点。
    """
    # 按照需求强度排序节点
    sorted_nodes = sorted(demand_intensity_dict.items(), key=lambda x: x[1], reverse=True)

    # 选择前 max_sites 个节点作为候选站点
    selected_stations = [node for node, _ in sorted_nodes[:max_sites]]

    return selected_stations


# 示例：假设 weights 是你已经定义的权重
street_count_weight = weights[2]
highway_weight = weights[1]
aadt_weight = weights[0]

# 假设 uncovered_nodes 和 network.G 是你已经定义的未覆盖节点和图对象
demand_intensity = compute_demand_intensity(
    network.G, uncovered_nodes,
    street_count_weight, highway_weight, aadt_weight
)

# 根据需求强度选择前 max_sites 个候选站点
max_sites = 30  # 最大站点数量
selected_stations = select_candidate_stations(demand_intensity, max_sites)

print(f"Selected stations: {selected_stations}")

# 假设 selected_stations 是一个 DataFrame
# 如果 selected_stations 是一个列表，可以将它转换为 DataFrame
selected_stations_df = pd.DataFrame(selected_stations)

# 确保 selected_stations 和 bus_stops 在列名上对齐，合并它们
bus_stops = pd.concat([bus_stops, selected_stations_df], ignore_index=True)

# ============================ 优化路线生成 ============================ #
'''
def generate_routes(graph, selected_stations):
    routes = []
    for station in selected_stations:
        if station in graph:
            shortest_path = nx.shortest_path(graph, source=station, weight='length')
            routes.append(shortest_path)
        else:
            print(f"Node {station} not found in graph")
    return routes
'''

def generate_routes(graph, selected_stations, min_nodes=10):
    routes = []
    for station in selected_stations:
        if station in graph:
            # 获取从当前站点出发的最短路径，按节点数量过滤
            shortest_path = nx.shortest_path(graph, source=station, weight='length')
            # 检查路径的节点数是否符合要求
            if len(shortest_path) >= min_nodes:
                routes.append(shortest_path)
            else:
                print(f"Path for station {station} has fewer than {min_nodes} nodes.")
        else:
            print(f"Node {station} not found in graph.")
    return routes
# ============================ 优化频率与排队论 ============================ #
def optimize_frequency(demand, capacity, cost_weight=1):
    frequency = demand / capacity
    waiting_time_cost = 1 / (2 * frequency)
    operating_cost = frequency * cost_weight
    total_cost = waiting_time_cost + operating_cost
    return frequency, total_cost

# 生成公交路线
graph = nx.random_geometric_graph(10000, 0.125)
routes = generate_routes(graph, bus_stops_dict)
print(f"Generated Routes: {routes}")

# 调整频率与排队论
for station in bus_stops_dict:
    demand = np.random.randint(50, 100)
    capacity = 40
    frequency, total_cost = optimize_frequency(demand, capacity)
    print(f"Station {station}: Frequency: {frequency}, Cost: {total_cost}")


def plot_bus_network_with_coverage(bus_network, nodes_dict, uncovered_nodes):
    pos = {node: data['pos'] for node, data in bus_network.G_bus.nodes(data=True)}

    plt.figure(figsize=(12, 8))
    nx.draw(
        bus_network.G_bus,
        pos,
        node_size=20,
        edge_color="blue",
        width=1,
        with_labels=False,
        node_color="green",
    )

    # 高亮未覆盖的节点
    uncovered_pos = [nodes_dict[node]['pos'] for node in uncovered_nodes]
    uncovered_x, uncovered_y = zip(*uncovered_pos)
    plt.scatter(uncovered_x, uncovered_y, color='red', label='Uncovered Nodes', s=30)

    plt.title("Bus Network with Uncovered Nodes Highlighted")
    plt.legend()
    plt.savefig("覆盖结点图1.png", format="png", dpi=300, bbox_inches="tight")
    plt.show()


plot_bus_network_with_coverage(bus_network, nodes_dict, uncovered_nodes)


def plot_coverage_heatmap(nodes_dict, total_coverage_nodes):
    node_positions = np.array([data['pos'] for data in nodes_dict.values()])
    covered_positions = np.array([nodes_dict[node]['pos'] for node in total_coverage_nodes])

    plt.figure(figsize=(10, 8))
    plt.scatter(node_positions[:, 0], node_positions[:, 1], color='lightgrey', label='Nodes', s=10)
    plt.scatter(covered_positions[:, 0], covered_positions[:, 1], color='lightblue', label='Covered Nodes', s=20)
    plt.title("Bus Network with Uncovered Nodes Highlighted")
    plt.xlabel("Longitude")
    plt.ylabel("Latitude")
    plt.legend()
    plt.savefig("覆盖结点图2.png", format="png", dpi=300, bbox_inches="tight")
    plt.show()



plot_coverage_heatmap(nodes_dict, total_coverage_nodes)


def plot_coverage_statistics(bus_stops_dict, nodes_dict, max_distance):
    stop_coverages = []
    for stop_id, stop_data in bus_stops_dict.items():
        coverage, _ = calculate_coverage_for_station(nodes_dict, stop_data, max_distance)
        stop_coverages.append((stop_id, coverage))

    stop_coverages = sorted(stop_coverages, key=lambda x: x[1], reverse=True)
    stop_ids, coverages = zip(*stop_coverages)

    plt.figure(figsize=(12, 10))
    plt.bar(stop_ids, coverages, color='skyblue')
    plt.title("Coverage Percentage for Each Bus Stop")
    plt.xlabel("Bus Stop ID")
    plt.ylabel("Coverage Percentage")
    plt.xticks(rotation=90)
    plt.savefig("覆盖率统计柱状图.png", format="png", dpi=300, bbox_inches="tight")
    plt.show()



plot_coverage_statistics(bus_stops_dict, nodes_dict, max_distance)

