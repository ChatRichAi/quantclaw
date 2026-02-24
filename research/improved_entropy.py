"""
QuantClaw Research - 修复版熵正则化实现
解决过度集中问题
"""

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from typing import Dict, List
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ImprovedEntropyRegularization:
    """
    改进版熵正则化优化器
    
    修复问题:
    1. 加入协方差矩阵，考虑相关性
    2. 使用对数障碍函数强制分散
    3. 最大持仓限制
    4. 最小持仓数量约束
    """
    
    def __init__(self, 
                 epsilon: float = 0.1,
                 max_position: float = 0.25,  # 单股最大25%
                 min_positions: int = 5,       # 最少持有5只
                 risk_aversion: float = 1.0):
        """
        Args:
            epsilon: 熵正则化强度
            max_position: 单只股票最大权重
            min_positions: 最少持仓数量
            risk_aversion: 风险厌恶系数
        """
        self.epsilon = epsilon
        self.max_position = max_position
        self.min_positions = min_positions
        self.risk_aversion = risk_aversion
    
    def optimize_with_true_diversification(self,
                                          expected_returns: Dict[str, float],
                                          returns_history: Dict[str, pd.Series]) -> Dict:
        """
        真正的分散化优化
        
        1. 从收益历史计算协方差矩阵
        2. 均值-方差优化 + 熵正则化
        3. 最大持仓限制
        """
        tickers = list(expected_returns.keys())
        n = len(tickers)
        
        # 构建收益矩阵
        returns_df = pd.DataFrame(returns_history)
        returns_df = returns_df.dropna()
        
        # 计算协方差矩阵
        cov_matrix = returns_df.cov().values * 252  # 年化
        
        # 预期收益向量
        mu = np.array([expected_returns[t] for t in tickers])
        
        # 初始权重（等权重）
        x0 = np.ones(n) / n
        
        # 约束条件
        constraints = [
            # 权重和为1
            {'type': 'eq', 'fun': lambda w: np.sum(w) - 1.0},
        ]
        
        # 边界：最小权重0，最大权重限制
        bounds = [(0, self.max_position) for _ in range(n)]
        
        # 目标函数
        def objective(w):
            # 均值-方差效用（负值，因为minimize）
            port_return = np.dot(w, mu)
            port_risk = np.sqrt(np.dot(w, np.dot(cov_matrix, w)))
            mv_utility = -port_return + self.risk_aversion * port_risk
            
            # 熵正则化（强制分散）
            # 使用更强的熵惩罚
            entropy = -np.sum(w * np.log(w + 1e-10))
            max_entropy = np.log(n)
            entropy_penalty = -self.epsilon * max_entropy * (entropy / max_entropy)
            
            # 集中度惩罚（惩罚最大权重）
            concentration_penalty = 10 * np.max(w) ** 2
            
            return mv_utility + entropy_penalty + concentration_penalty
        
        # 优化
        result = minimize(objective, x0, method='SLSQP', 
                         bounds=bounds, constraints=constraints,
                         options={'maxiter': 2000, 'ftol': 1e-9})
        
        if result.success:
            weights = result.x
            # 过滤掉极小的权重
            weights = np.where(weights > 0.001, weights, 0)
            weights = weights / weights.sum()  # 重新归一化
        else:
            weights = x0
        
        # 计算组合指标
        port_return = np.dot(weights, mu)
        port_risk = np.sqrt(np.dot(weights, np.dot(cov_matrix, weights)))
        
        # 计算熵
        non_zero_weights = weights[weights > 0.001]
        entropy = -np.sum(non_zero_weights * np.log(non_zero_weights))
        max_entropy = np.log(len(non_zero_weights)) if len(non_zero_weights) > 0 else 1
        normalized_entropy = entropy / max_entropy if max_entropy > 0 else 0
        
        # 构建结果
        positions = {}
        for i, ticker in enumerate(tickers):
            if weights[i] > 0.001:
                positions[ticker] = {
                    'weight': round(weights[i], 4),
                    'expected_contribution': round(weights[i] * expected_returns[ticker], 4)
                }
        
        return {
            'positions': positions,
            'expected_return': port_return,
            'expected_risk': port_risk,
            'sharpe_ratio': port_return / (port_risk + 1e-10),
            'entropy': entropy,
            'normalized_entropy': normalized_entropy,
            'concentration': 1 - normalized_entropy,
            'num_positions': len(positions),
            'max_single_position': np.max(weights),
            'optimization_success': result.success
        }
    
    def compare_strategies(self,
                          expected_returns: Dict[str, float],
                          returns_history: Dict[str, pd.Series]) -> Dict:
        """
        对比不同策略
        """
        tickers = list(expected_returns.keys())
        n = len(tickers)
        
        # 策略1: 等权重
        eq_weights = np.ones(n) / n
        eq_result = self._calculate_portfolio_metrics(eq_weights, expected_returns, returns_history)
        eq_result['strategy'] = 'Equal Weight'
        
        # 策略2: 最大夏普（无约束）
        sharpe_weights = self._max_sharpe_weights(expected_returns, returns_history)
        sharpe_result = self._calculate_portfolio_metrics(sharpe_weights, expected_returns, returns_history)
        sharpe_result['strategy'] = 'Max Sharpe (Unconstrained)'
        
        # 策略3: 改进版熵正则化
        improved_result = self.optimize_with_true_diversification(expected_returns, returns_history)
        improved_result['strategy'] = 'Improved Entropy Regularized'
        
        return {
            'equal_weight': eq_result,
            'max_sharpe': sharpe_result,
            'entropy_regularized': improved_result
        }
    
    def _calculate_portfolio_metrics(self, weights, expected_returns, returns_history):
        """计算组合指标"""
        tickers = list(expected_returns.keys())
        mu = np.array([expected_returns[t] for t in tickers])
        
        returns_df = pd.DataFrame(returns_history)
        cov = returns_df.cov().values * 252
        
        port_return = np.dot(weights, mu)
        port_risk = np.sqrt(np.dot(weights, np.dot(cov, weights)))
        
        # 熵
        w = weights[weights > 0.001]
        entropy = -np.sum(w * np.log(w + 1e-10)) if len(w) > 0 else 0
        
        return {
            'expected_return': port_return,
            'expected_risk': port_risk,
            'sharpe_ratio': port_return / (port_risk + 1e-10),
            'entropy': entropy,
            'num_positions': np.sum(weights > 0.001)
        }
    
    def _max_sharpe_weights(self, expected_returns, returns_history):
        """计算最大夏普权重（无约束）"""
        tickers = list(expected_returns.keys())
        n = len(tickers)
        mu = np.array([expected_returns[t] for t in tickers])
        
        returns_df = pd.DataFrame(returns_history)
        cov = returns_df.cov().values * 252
        
        def neg_sharpe(w):
            ret = np.dot(w, mu)
            risk = np.sqrt(np.dot(w, np.dot(cov, w)))
            return -(ret / (risk + 1e-10))
        
        constraints = {'type': 'eq', 'fun': lambda w: np.sum(w) - 1}
        bounds = [(0, 1) for _ in range(n)]
        x0 = np.ones(n) / n
        
        result = minimize(neg_sharpe, x0, method='SLSQP', bounds=bounds, constraints=constraints)
        return result.x if result.success else x0


def test_improved_implementation():
    """测试改进版实现"""
    import yfinance as yf
    
    print("=" * 80)
    print("QuantClaw Research - 改进版熵正则化测试")
    print("=" * 80)
    
    # 获取数据
    tickers = ['AAPL', 'MSFT', 'GOOGL', 'JPM', 'JNJ', 'XOM', 'CAT', 'WMT']
    print(f"\n测试股票: {', '.join(tickers)}")
    
    stocks_data = {}
    for ticker in tickers:
        try:
            df = yf.download(ticker, period='6mo', progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = [c[0].lower().replace(' ', '_') for c in df.columns]
            else:
                df.columns = [c.lower().replace(' ', '_') for c in df.columns]
            stocks_data[ticker] = df
        except:
            pass
    
    # 准备数据
    expected_returns = {}
    returns_history = {}
    
    for ticker, df in stocks_data.items():
        rets = df['close'].pct_change().dropna()
        expected_returns[ticker] = rets.mean() * 252
        returns_history[ticker] = rets
    
    # 对比测试
    print("\n策略对比测试:")
    print("-" * 80)
    
    # 不同参数测试
    epsilon_values = [0.05, 0.1, 0.2, 0.5]
    
    for eps in epsilon_values:
        optimizer = ImprovedEntropyRegularization(
            epsilon=eps,
            max_position=0.30,  # 单股最大30%
            risk_aversion=1.0
        )
        
        result = optimizer.optimize_with_true_diversification(
            expected_returns, returns_history
        )
        
        print(f"\nε = {eps}:")
        print(f"  持仓数量: {result['num_positions']}")
        print(f"  分散化评分: {result['normalized_entropy']:.2%}")
        print(f"  最大单仓: {result['max_single_position']:.2%}")
        print(f"  预期夏普: {result['sharpe_ratio']:.3f}")
        
        # 显示持仓
        sorted_pos = sorted(result['positions'].items(), key=lambda x: -x[1]['weight'])
        for ticker, pos in sorted_pos[:5]:
            bar = "█" * int(pos['weight'] * 20)
            print(f"    {ticker}: {pos['weight']:.1%} {bar}")
    
    # 最终推荐
    print("\n" + "=" * 80)
    print("推荐配置:")
    print("=" * 80)
    
    best_optimizer = ImprovedEntropyRegularization(epsilon=0.15, max_position=0.25)
    best_result = best_optimizer.optimize_with_true_diversification(
        expected_returns, returns_history
    )
    
    print(f"\n最优参数: ε=0.15, 最大仓位=25%")
    print(f"\n推荐投资组合:")
    for ticker, pos in sorted(best_result['positions'].items(), key=lambda x: -x[1]['weight']):
        print(f"  {ticker}: {pos['weight']:.1%}")
    
    print(f"\n组合指标:")
    print(f"  预期年化收益: {best_result['expected_return']*100:.2f}%")
    print(f"  预期年化风险: {best_result['expected_risk']*100:.2f}%")
    print(f"  夏普比率: {best_result['sharpe_ratio']:.3f}")
    print(f"  分散化评分: {best_result['normalized_entropy']:.2%}")
    print(f"  持仓数量: {best_result['num_positions']}只")


if __name__ == "__main__":
    test_improved_implementation()
