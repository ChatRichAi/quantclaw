"""
QuantClaw Research - 论文复现实现
基于抓取论文的方法实现

论文#1: Forecasting Evolving Composition - 组成预测方法
论文#3: Entropy-Regularized Options - 熵正则化方法
"""

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize
from typing import Dict, List, Tuple, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ForecastingCompositionMethods:
    """
    论文#1: Forecasting the Evolving Composition
    组成预测与分解方法
    应用于：多因子组合权重动态调整
    """
    
    def __init__(self):
        self.weights_history = []
    
    def evolving_composition_forecast(self, 
                                     factors: pd.DataFrame,
                                     returns: pd.Series,
                                     window: int = 60,
                                     forecast_horizon: int = 5) -> Dict:
        """
        演变组成预测
        
        动态调整多因子组合权重，基于近期表现预测未来最优组成
        
        Args:
            factors: DataFrame of factor exposures (e.g., momentum, value, etc.)
            returns: Actual returns series
            window: lookback window
            forecast_horizon: how many days ahead to forecast
            
        Returns:
            optimal_weights: predicted optimal factor weights
            composition_trend: direction of composition evolution
            confidence: confidence in forecast
        """
        if len(factors) < window + forecast_horizon:
            return self._default_weights(factors.shape[1])
        
        # 1. 计算滚动因子收益
        factor_returns = {}
        for col in factors.columns:
            # 计算因子与收益的相关性
            corr = factors[col].rolling(window).corr(returns)
            factor_returns[col] = corr.dropna()
        
        # 2. 检测组成演变趋势
        trend_scores = {}
        for col, fr in factor_returns.items():
            if len(fr) < 10:
                trend_scores[col] = 0.5
                continue
            
            # 线性回归检测趋势
            x = np.arange(len(fr))
            slope, intercept, r_value, p_value, std_err = stats.linregress(x, fr)
            
            # 归一化趋势分数 (-1 to 1)
            trend_scores[col] = np.tanh(slope * 100)  # 缩放使斜率更敏感
        
        # 3. 基于趋势预测未来权重
        base_weights = np.ones(len(factors.columns)) / len(factors.columns)
        
        for i, col in enumerate(factors.columns):
            trend = trend_scores.get(col, 0)
            # 正向趋势增加权重，负向趋势减少权重
            adjustment = 1 + trend * 0.5  # 最大调整50%
            base_weights[i] *= adjustment
        
        # 归一化
        optimal_weights = base_weights / base_weights.sum()
        
        # 4. 计算置信度（基于趋势一致性）
        trend_values = list(trend_scores.values())
        consistency = 1 - np.std(trend_values)  # 趋势越一致，置信度越高
        confidence = np.clip(consistency, 0, 1)
        
        # 5. 确定组成演变方向
        avg_trend = np.mean(trend_values)
        if avg_trend > 0.2:
            composition_trend = "increasing_factor_exposure"
        elif avg_trend < -0.2:
            composition_trend = "decreasing_factor_exposure"
        else:
            composition_trend = "stable_composition"
        
        return {
            'optimal_weights': dict(zip(factors.columns, optimal_weights)),
            'composition_trend': composition_trend,
            'confidence': confidence,
            'trend_scores': trend_scores,
            'forecast_horizon': forecast_horizon
        }
    
    def _default_weights(self, n_factors: int) -> Dict:
        """默认等权重"""
        weights = np.ones(n_factors) / n_factors
        return {
            'optimal_weights': {f'factor_{i}': w for i, w in enumerate(weights)},
            'composition_trend': 'unknown',
            'confidence': 0.5
        }
    
    def apply_to_strategy(self, 
                         stock_data: pd.DataFrame,
                         features: List[str],
                         current_weights: Optional[Dict] = None) -> Dict:
        """
        将组成预测应用于策略权重调整
        
        Args:
            stock_data: 股票特征数据
            features: 使用的特征列表
            current_weights: 当前策略权重
            
        Returns:
            调整后的策略配置
        """
        # 构建因子DataFrame
        factor_df = stock_data[features] if all(f in stock_data.columns for f in features) else stock_data.select_dtypes(include=[np.number])
        
        returns = stock_data['close'].pct_change()
        
        forecast = self.evolving_composition_forecast(factor_df, returns)
        
        # 转换为策略建议
        strategy_adjustment = {
            'position_size_multiplier': 1.0 + (forecast['confidence'] - 0.5),
            'preferred_factors': [
                k for k, v in forecast['optimal_weights'].items() 
                if v > np.mean(list(forecast['optimal_weights'].values()))
            ],
            'avoid_factors': [
                k for k, v in forecast['optimal_weights'].items() 
                if v < np.mean(list(forecast['optimal_weights'].values())) * 0.5
            ],
            'confidence': forecast['confidence']
        }
        
        return {
            'forecast': forecast,
            'strategy_adjustment': strategy_adjustment
        }


class EntropyRegularizedMethods:
    """
    论文#3: Entropy-Regularized Penalization Schemes
    熵正则化方法
    应用于：投资组合优化、风险管理
    """
    
    def __init__(self, epsilon: float = 0.1):
        """
        Args:
            epsilon: 熵正则化强度参数
        """
        self.epsilon = epsilon
    
    def entropy_regularized_optimization(self,
                                        expected_returns: np.ndarray,
                                        cov_matrix: np.ndarray,
                                        risk_aversion: float = 1.0) -> Dict:
        """
        熵正则化投资组合优化
        
        在传统均值-方差优化中加入熵正则化项，鼓励分散投资
        
        目标函数: max(w'μ - λ/2 * w'Σw + ε * H(w))
        其中 H(w) = -Σ w_i log(w_i) 是熵
        
        Args:
            expected_returns: 预期收益向量
            cov_matrix: 协方差矩阵
            risk_aversion: 风险厌恶系数
            
        Returns:
            optimal_weights: 最优权重
            entropy: 投资组合熵
            sharpe_improvement: 相对于等权重的改进
        """
        n_assets = len(expected_returns)
        
        # 初始权重（等权重）
        x0 = np.ones(n_assets) / n_assets
        
        # 约束：权重和为1，非负
        constraints = [
            {'type': 'eq', 'fun': lambda w: np.sum(w) - 1.0}
        ]
        bounds = [(0, 1) for _ in range(n_assets)]
        
        # 目标函数（负值，因为minimize）
        def objective(w):
            # 均值-方差效用
            mv_utility = -np.dot(w, expected_returns) + risk_aversion * 0.5 * np.dot(w, np.dot(cov_matrix, w))
            
            # 熵正则化项（负号因为我们要最大化熵）
            # 添加小值避免log(0)
            entropy_term = -self.epsilon * np.sum(w * np.log(w + 1e-10))
            
            return mv_utility + entropy_term
        
        # 优化
        result = minimize(objective, x0, method='SLSQP', 
                         bounds=bounds, constraints=constraints,
                         options={'maxiter': 1000})
        
        if result.success:
            optimal_weights = result.x
            # 归一化确保和为1
            optimal_weights = optimal_weights / optimal_weights.sum()
        else:
            # 失败时返回等权重
            optimal_weights = x0
        
        # 计算投资组合熵
        portfolio_entropy = -np.sum(optimal_weights * np.log(optimal_weights + 1e-10))
        max_entropy = np.log(n_assets)
        normalized_entropy = portfolio_entropy / max_entropy if max_entropy > 0 else 0
        
        # 计算预期收益和风险
        port_return = np.dot(optimal_weights, expected_returns)
        port_risk = np.sqrt(np.dot(optimal_weights, np.dot(cov_matrix, optimal_weights)))
        
        # 相对于等权重的改进
        eq_weight_return = np.mean(expected_returns)
        eq_weight_risk = np.sqrt(np.mean(np.diag(cov_matrix)))  # 简化估计
        
        sharpe_optimal = port_return / (port_risk + 1e-10)
        sharpe_equal = eq_weight_return / (eq_weight_risk + 1e-10)
        sharpe_improvement = (sharpe_optimal - sharpe_equal) / (abs(sharpe_equal) + 1e-10)
        
        return {
            'optimal_weights': optimal_weights,
            'entropy': portfolio_entropy,
            'normalized_entropy': normalized_entropy,
            'expected_return': port_return,
            'expected_risk': port_risk,
            'sharpe_ratio': sharpe_optimal,
            'sharpe_improvement': sharpe_improvement,
            'concentration': 1 - normalized_entropy  # 集中度 = 1 - 熵率
        }
    
    def apply_to_position_sizing(self,
                                candidate_stocks: List[str],
                                expected_returns: Dict[str, float],
                                volatilities: Dict[str, float],
                                correlations: Optional[pd.DataFrame] = None) -> Dict:
        """
        将熵正则化应用于仓位分配
        
        Args:
            candidate_stocks: 候选股票列表
            expected_returns: 预期收益字典
            volatilities: 波动率字典
            correlations: 相关性矩阵
            
        Returns:
            仓位配置建议
        """
        n = len(candidate_stocks)
        
        # 构建预期收益向量
        mu = np.array([expected_returns.get(s, 0) for s in candidate_stocks])
        
        # 构建协方差矩阵
        if correlations is not None:
            # 使用提供的历史相关性
            corr = correlations.values if isinstance(correlations, pd.DataFrame) else correlations
        else:
            # 假设中等相关性
            corr = np.eye(n) * 0.7 + np.ones((n, n)) * 0.3
        
        vols = np.array([volatilities.get(s, 0.2) for s in candidate_stocks])
        cov = np.outer(vols, vols) * corr
        
        # 运行优化
        result = self.entropy_regularized_optimization(mu, cov)
        
        # 转换为仓位建议
        positions = {}
        for i, stock in enumerate(candidate_stocks):
            weight = result['optimal_weights'][i]
            if weight > 0.01:  # 只考虑大于1%的权重
                positions[stock] = {
                    'weight': round(weight, 4),
                    'expected_contribution': round(weight * expected_returns.get(stock, 0), 4)
                }
        
        # 添加风险分散度评估
        diversification_score = result['normalized_entropy']
        
        return {
            'positions': positions,
            'total_expected_return': result['expected_return'],
            'total_expected_risk': result['expected_risk'],
            'diversification_score': diversification_score,
            'concentration_risk': result['concentration'],
            'recommendation': self._diversification_recommendation(diversification_score)
        }
    
    def _diversification_recommendation(self, entropy_score: float) -> str:
        """基于熵值给出分散化建议"""
        if entropy_score > 0.8:
            return "高度分散，可适当集中"
        elif entropy_score > 0.5:
            return "分散度适中"
        elif entropy_score > 0.3:
            return "集中度较高，建议增加分散"
        else:
            return "过度集中，风险较高，强烈建议分散"
    
    def enhanced_risk_management(self,
                                portfolio_returns: pd.Series,
                                confidence_level: float = 0.95) -> Dict:
        """
        熵增强的风险管理
        
        使用熵概念评估收益分布的"不确定性"
        """
        returns = portfolio_returns.dropna()
        
        # 传统VaR
        var = np.percentile(returns, (1 - confidence_level) * 100)
        
        # 收益分布的熵（衡量不确定性）
        # 将收益分箱计算离散熵
        hist, bins = np.histogram(returns, bins=20, density=True)
        probs = hist / hist.sum()
        distribution_entropy = -np.sum(probs * np.log(probs + 1e-10))
        
        # 熵调整VaR
        # 高熵（更分散的分布）意味着更不确定，需要更保守的VaR
        entropy_adjustment = 1 + (distribution_entropy - 2.5) * 0.1  # 2.5是中等熵值
        adjusted_var = var * entropy_adjustment
        
        return {
            'traditional_var': var,
            'entropy_adjusted_var': adjusted_var,
            'distribution_entropy': distribution_entropy,
            'entropy_adjustment': entropy_adjustment,
            'interpretation': self._entropy_risk_interpretation(distribution_entropy)
        }
    
    def _entropy_risk_interpretation(self, entropy: float) -> str:
        """解释收益分布熵的风险含义"""
        if entropy > 3.0:
            return "收益分布高度分散/平坦，存在极端风险可能"
        elif entropy > 2.0:
            return "收益分布适中，风险相对可控"
        else:
            return "收益分布集中，但需警惕尾部风险"


class IntegratedResearchMethods:
    """
    集成论文方法的综合应用
    """
    
    def __init__(self):
        self.composition = ForecastingCompositionMethods()
        self.entropy_reg = EntropyRegularizedMethods(epsilon=0.1)
    
    def optimize_portfolio_with_research(self,
                                        stocks_data: Dict[str, pd.DataFrame],
                                        features: List[str]) -> Dict:
        """
        使用论文方法优化投资组合
        
        组合使用：
        1. 组成预测（论文#1）- 动态因子权重
        2. 熵正则化（论文#3）- 风险分散优化
        """
        # 1. 计算各股票的预期收益和波动率
        expected_returns = {}
        volatilities = {}
        
        for ticker, df in stocks_data.items():
            returns = df['close'].pct_change().dropna()
            expected_returns[ticker] = returns.mean() * 252  # 年化
            volatilities[ticker] = returns.std() * np.sqrt(252)
        
        # 2. 使用组成预测优化特征权重（论文#1）
        # 假设我们使用多个股票作为"因子"
        combined_returns = pd.DataFrame({
            t: d['close'].pct_change() for t, d in stocks_data.items()
        }).mean(axis=1)  # 市场平均收益作为基准
        
        factor_df = pd.DataFrame({
            t: d['close'].pct_change() for t, d in stocks_data.items()
        })
        
        composition_result = self.composition.evolving_composition_forecast(
            factor_df, combined_returns
        )
        
        # 3. 使用熵正则化优化仓位（论文#3）
        entropy_result = self.entropy_reg.apply_to_position_sizing(
            list(stocks_data.keys()),
            expected_returns,
            volatilities
        )
        
        # 4. 综合建议
        return {
            'composition_forecast': composition_result,
            'entropy_optimization': entropy_result,
            'integrated_recommendation': {
                'selected_stocks': list(entropy_result['positions'].keys()),
                'weights': {s: p['weight'] for s, p in entropy_result['positions'].items()},
                'diversification_score': entropy_result['diversification_score'],
                'confidence': composition_result['confidence'],
                'risk_level': 'medium' if entropy_result['diversification_score'] > 0.5 else 'high'
            }
        }


def demo_research_implementations():
    """演示论文方法实现"""
    print("=" * 80)
    print("QuantClaw Research - 论文方法实现演示")
    print("=" * 80)
    
    # 生成测试数据
    np.random.seed(42)
    dates = pd.date_range(end='2024-01-01', periods=100, freq='D')
    
    stocks_data = {}
    for ticker in ['AAPL', 'MSFT', 'GOOGL', 'AMZN']:
        returns = np.random.normal(0.001, 0.02, 100)
        prices = 100 * np.exp(np.cumsum(returns))
        stocks_data[ticker] = pd.DataFrame({
            'close': prices,
            'volume': np.random.randint(1000000, 10000000, 100)
        }, index=dates)
    
    print("\n【论文#1】组成预测方法")
    print("-" * 80)
    
    comp = ForecastingCompositionMethods()
    features = ['momentum', 'value', 'quality', 'growth']
    
    # 模拟因子数据
    factor_df = pd.DataFrame({
        'momentum': np.random.randn(100),
        'value': np.random.randn(100),
        'quality': np.random.randn(100),
        'growth': np.random.randn(100)
    }, index=dates)
    
    returns = pd.Series(np.random.randn(100) * 0.02 + 0.001, index=dates)
    
    forecast = comp.evolving_composition_forecast(factor_df, returns)
    
    print(f"最优因子权重:")
    for factor, weight in forecast['optimal_weights'].items():
        bar = "█" * int(weight * 20)
        print(f"  {factor:12s}: {weight:.3f} {bar}")
    
    print(f"\n组成趋势: {forecast['composition_trend']}")
    print(f"预测置信度: {forecast['confidence']:.2%}")
    
    print("\n【论文#3】熵正则化优化")
    print("-" * 80)
    
    entropy_opt = EntropyRegularizedMethods(epsilon=0.1)
    
    # 构建预期收益和协方差
    expected_rets = {t: np.random.normal(0.1, 0.05) for t in stocks_data.keys()}
    vols = {t: np.random.uniform(0.15, 0.35) for t in stocks_data.keys()}
    
    result = entropy_opt.apply_to_position_sizing(
        list(stocks_data.keys()),
        expected_rets,
        vols
    )
    
    print(f"建议仓位:")
    for stock, pos in result['positions'].items():
        bar = "█" * int(pos['weight'] * 20)
        print(f"  {stock:6s}: {pos['weight']:.3f} {bar}")
    
    print(f"\n分散化评分: {result['diversification_score']:.2%}")
    print(f"集中度风险: {result['concentration_risk']:.2%}")
    print(f"建议: {result['recommendation']}")
    
    print("\n【综合应用】")
    print("-" * 80)
    
    integrated = IntegratedResearchMethods()
    final_result = integrated.optimize_portfolio_with_research(stocks_data, features)
    
    print(f"最终投资组合:")
    for stock, weight in final_result['integrated_recommendation']['weights'].items():
        print(f"  {stock}: {weight:.2%}")
    
    print(f"\n风险等级: {final_result['integrated_recommendation']['risk_level']}")
    print(f"综合置信度: {final_result['integrated_recommendation']['confidence']:.2%}")
    
    print("\n" + "=" * 80)
    print("论文方法实现完成！")
    print("=" * 80)


if __name__ == "__main__":
    demo_research_implementations()
