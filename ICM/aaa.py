import networkx as nx
import pandas as pd
import matplotlib.pyplot as plt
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

    def plan_routes(self, min_nodes=10):
        # 获取所有站点
        nodes = list(self.G_bus.nodes())
        routes = []
        covered_nodes = set()

        # 遍历所有站点，确保每个站点都被覆盖
        while len(covered_nodes) < len(nodes):
            start_node = None
            # 找到一个未覆盖的起点
            for node in nodes:
                if node not in covered_nodes:
                    start_node = node
                    break

            if start_node is None:
                break

            # 使用 Dijkstra 算法计算从 start_node 出发的最短路径
            shortest_path = nx.single_source_dijkstra_path(self.G_bus, start_node, weight='length')

            # 选择当前路径
            current_route = []
            current_node = start_node

            # 遍历路径，直到路径的长度大于等于 min_nodes
            while len(current_route) < min_nodes and current_node not in covered_nodes:
                current_route.append(current_node)
                covered_nodes.add(current_node)
                neighbors = shortest_path[current_node]
                current_node = neighbors[-1]  # 选择下一个节点

            routes.append(current_route)

        return routes


# 实例化并构建公交网络
bus_network = BusNetwork()
bus_network.build_bus_network(bus_routes, gdf_bus_stops)

# 可视化
bus_network.plot_network()

# 规划所有路线
routes = bus_network.plan_routes(min_nodes=10)

# 输出规划的路线
for i, route in enumerate(routes):
    print(f"Route {i + 1}: {route}")