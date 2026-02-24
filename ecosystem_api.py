#!/usr/bin/env python3
"""
QuantClaw Ecosystem API Server
生态数据API服务器 - 为可视化提供实时数据
"""

import json
import sqlite3
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading
from collections import Counter
from math import log

DB_PATH = "/Users/oneday/.openclaw/workspace/quantclaw/evolution_hub.db"


def get_ecosystem_data():
    """从数据库获取最新生态数据"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 获取所有基因
    cursor.execute('SELECT * FROM genes ORDER BY created_at DESC')
    rows = cursor.fetchall()
    
    nodes = []
    links = []
    
    # 颜色配置
    type_colors = {
        'strategy': "#e94560",
        'factor': "#0ea5e9", 
        'paper': "#10b981",
        'agent': "#f59e0b",
        'asset': "#8b5cf6"
    }
    
    # 为每个基因创建节点
    for i, row in enumerate(rows):
        gene_id = row[0]
        name = row[1]
        formula = row[3]
        generation = row[8]
        parent_id = row[7]
        
        # 确定节点类型
        if generation == 0:
            node_type = 'paper' if 'paper' in str(row[5]) else 'factor'
        elif 'RSI' in formula or 'MACD' in formula or 'SMA' in formula:
            node_type = 'strategy'
        else:
            node_type = 'factor'
        
        # 节点大小基于代数
        radius = min(15 + generation * 2, 30)
        
        node = {
            "id": gene_id,
            "name": name[:30],
            "type": node_type,
            "formula": formula[:50],
            "generation": generation,
            "radius": radius,
            "color": type_colors.get(node_type, "#0ea5e9")
        }
        nodes.append(node)
        
        # 创建父子关系连接
        if parent_id and '+' not in str(parent_id):  # 单父代
            links.append({
                "source": parent_id,
                "target": gene_id,
                "type": "evolved_from"
            })
        elif parent_id and '+' in str(parent_id):  # 交叉
            parents = str(parent_id).split('+')[:2]
            for p in parents:
                links.append({
                    "source": p,
                    "target": gene_id,
                    "type": "crossover"
                })
    
    # 链路共享计数，用于可视化信任/复用强度
    parent_usage = Counter(link["source"] for link in links if link.get("source"))
    for link in links:
        link["shared_count"] = parent_usage.get(link["source"], 1)

    # 获取统计信息
    cursor.execute('SELECT COUNT(*) FROM genes')
    total_genes = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(DISTINCT parent_gene_id) FROM genes WHERE parent_gene_id IS NOT NULL')
    unique_parents = cursor.fetchone()[0]
    
    # 信任分（如果已启用 agent_reputation）
    top_agent_score = 0.0
    try:
        cursor.execute('SELECT MAX(score) FROM agent_reputation')
        top_agent_score = cursor.fetchone()[0] or 0.0
    except sqlite3.OperationalError:
        top_agent_score = 0.0

    conn.close()
    
    # 限制显示数量，并确保 links 只引用存在的节点
    display_nodes = nodes[:100]
    node_ids = {n["id"] for n in display_nodes}
    
    # 过滤 links，确保 source 和 target 都存在于 node_ids 中
    valid_links = [
        link for link in links 
        if link["source"] in node_ids and link["target"] in node_ids
    ]
    
    # Shannon 多样性（用于 Negentropy 指标）
    formula_counter = Counter(n["formula"] for n in display_nodes if n.get("formula"))
    shannon_diversity = 0.0
    total_formula = sum(formula_counter.values())
    if total_formula > 0:
        for count in formula_counter.values():
            p = count / total_formula
            shannon_diversity -= p * log(p) if p > 0 else 0.0

    return {
        "nodes": display_nodes,
        "links": valid_links[:200],
        "stats": {
            "total_genes": total_genes,
            "total_nodes": len(display_nodes),
            "total_links": len(valid_links),
            "unique_lineages": unique_parents,
            "negentropy_saved_compute": len(valid_links),
            "shannon_diversity": shannon_diversity,
            "top_agent_score": top_agent_score,
            "timestamp": datetime.now().isoformat()
        }
    }


class APIHandler(BaseHTTPRequestHandler):
    """API请求处理器"""
    
    def do_GET(self):
        """处理GET请求"""
        if self.path == '/api/ecosystem':
            # 获取生态数据
            data = get_ecosystem_data()
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
            
        elif self.path == '/api/stats':
            # 获取统计数据
            data = get_ecosystem_data()['stats']
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
            
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        """静默日志"""
        pass


def start_api_server(port=8889):
    """启动API服务器"""
    server = HTTPServer(('localhost', port), APIHandler)
    print(f"🌐 Ecosystem API Server started at http://localhost:{port}")
    print(f"   Endpoints:")
    print(f"   - GET /api/ecosystem  (完整生态数据)")
    print(f"   - GET /api/stats      (统计数据)")
    server.serve_forever()


if __name__ == "__main__":
    start_api_server()
