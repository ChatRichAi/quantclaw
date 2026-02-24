"""
QuantClaw Research - 论文方法集成
将论文实现集成到主决策层
"""

import sys
sys.path.insert(0, '/Users/oneday/.openclaw/workspace/quantclaw')

from research.paper_implementations import (
    ForecastingCompositionMethods,
    EntropyRegularizedMethods,
    IntegratedResearchMethods
)
from decision_layer import DecisionLayer, StrategyParameters
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ResearchEnhancedDecisionLayer(DecisionLayer):
    """
    研究增强的决策层
    集成学术论文方法
    """
    
    def __init__(self):
        super().__init__()
        self.composition_methods = ForecastingCompositionMethods()
        self.entropy_methods = EntropyRegularizedMethods(epsilon=0.1)
        self.integrated_methods = IntegratedResearchMethods()
    
    def match_strategies_enhanced(self,
                                 mbti_type: str,
                                 dimension_scores: dict,
                                 features_df,
                                 returns_series,
                                 market_regime=None,
                                 top_n: int = 3) -> list:
        """
        研究增强的策略匹配
        
        在原有策略匹配基础上，加入：
        1. 组成预测调整因子权重
        2. 熵正则化优化仓位
        """
        # 1. 获取基础策略推荐
        base_recommendations = self.matcher.match_strategies(
            mbti_type, dimension_scores, market_regime, top_n
        )
        
        if features_df is None or returns_series is None:
            return base_recommendations
        
        try:
            # 2. 应用组成预测优化（论文#1）
            composition_result = self.composition_methods.evolving_composition_forecast(
                features_df, returns_series
            )
            
            # 3. 根据组成预测调整策略权重
            for rec in base_recommendations:
                # 基于组成趋势调整策略权重
                if composition_result['composition_trend'] == 'increasing_factor_exposure':
                    # 趋势增强，增加趋势跟踪类策略权重
                    if 'trend' in rec.strategy_type.lower() or 'momentum' in rec.strategy_type.lower():
                        rec.weight *= 1.2
                
                elif composition_result['composition_trend'] == 'decreasing_factor_exposure':
                    # 趋势减弱，增加均值回归类策略权重
                    if 'reversion' in rec.strategy_type.lower() or 'contrarian' in rec.strategy_type.lower():
                        rec.weight *= 1.2
                
                # 基于置信度调整仓位建议
                confidence_adj = composition_result['confidence']
                rec.parameters.position_size *= (0.8 + confidence_adj * 0.4)
            
            # 4. 重新归一化权重
            total_weight = sum(r.weight for r in base_recommendations)
            if total_weight > 0:
                for rec in base_recommendations:
                    rec.weight /= total_weight
            
            logger.info(f"Applied composition forecasting adjustment (confidence: {composition_result['confidence']:.2%})")
            
        except Exception as e:
            logger.warning(f"Composition adjustment failed: {e}, using base recommendations")
        
        return base_recommendations
    
    def optimize_position_with_entropy(self,
                                      candidate_stocks: list,
                                      expected_returns: dict,
                                      volatilities: dict,
                                      mbti_type: str) -> dict:
        """
        使用熵正则化优化仓位（论文#3）
        """
        try:
            result = self.entropy_methods.apply_to_position_sizing(
                candidate_stocks, expected_returns, volatilities
            )
            
            # 根据MBTI类型调整熵正则化强度
            # 高风险偏好类型(ENTP, ESTP等)可以容忍更高集中度
            high_risk_types = ['ENTP', 'ESTP', 'ENFP', 'ESFP']
            if mbti_type in high_risk_types and result['diversification_score'] < 0.3:
                result['risk_acceptance'] = 'acceptable_for_high_risk_profile'
            
            return result
            
        except Exception as e:
            logger.error(f"Entropy optimization failed: {e}")
            return {
                'positions': {},
                'diversification_score': 0.5,
                'recommendation': 'use_equal_weight'
            }


def demo_research_integration():
    """演示研究方法与主系统集成"""
    import yfinance as yf
    import pandas as pd
    import numpy as np
    
    print("=" * 80)
    print("QuantClaw Research - 论文方法与主系统集成演示")
    print("=" * 80)
    
    # 获取测试数据
    print("\n获取股票数据...")
    tickers = ['AAPL', 'MSFT', 'NVDA', 'JPM']
    stocks_data = {}
    
    for ticker in tickers:
        df = yf.download(ticker, period='3mo', progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0].lower().replace(' ', '_') for c in df.columns]
        else:
            df.columns = [c.lower().replace(' ', '_') for c in df.columns]
        stocks_data[ticker] = df
    
    # 模拟特征数据
    print("构建因子特征...")
    returns_dict = {}
    for t, d in stocks_data.items():
        returns_dict[t] = d['close'].pct_change()
    
    factor_df = pd.DataFrame(returns_dict).fillna(0)
    market_return = factor_df.mean(axis=1)
    
    # 初始化研究增强决策层
    print("\n初始化研究增强决策层...")
    decision = ResearchEnhancedDecisionLayer()
    
    # 模拟MBTI分析结果
    mbti_type = "INTJ"
    dimension_scores = {'ie': 0.35, 'ns': 0.68, 'tf': 0.42, 'jp': 0.71}
    
    # 1. 测试研究增强策略匹配
    print("\n【测试1】研究增强策略匹配（论文#1: 组成预测）")
    print("-" * 80)
    
    recommendations = decision.match_strategies_enhanced(
        mbti_type=mbti_type,
        dimension_scores=dimension_scores,
        features_df=factor_df,
        returns_series=market_return,
        top_n=3
    )
    
    print(f"MBTI类型: {mbti_type}")
    for i, rec in enumerate(recommendations, 1):
        print(f"{i}. {rec.strategy_name} (权重: {rec.weight:.1%})")
        print(f"   类型: {rec.strategy_type}")
        print(f"   仓位建议: {rec.parameters.position_size:.0%}")
    
    # 2. 测试熵正则化仓位优化
    print("\n【测试2】熵正则化仓位优化（论文#3）")
    print("-" * 80)
    
    expected_returns = {}
    volatilities = {}
    for t, d in stocks_data.items():
        rets = d['close'].pct_change().dropna()
        expected_returns[t] = rets.mean() * 252
        volatilities[t] = rets.std() * np.sqrt(252)
    
    position_result = decision.optimize_position_with_entropy(
        candidate_stocks=tickers,
        expected_returns=expected_returns,
        volatilities=volatilities,
        mbti_type=mbti_type
    )
    
    print(f"优化后仓位:")
    for stock, pos in position_result['positions'].items():
        bar = "█" * int(pos['weight'] * 20)
        print(f"  {stock:6s}: {pos['weight']:.2%} {bar}")
    
    print(f"\n分散化评分: {position_result['diversification_score']:.2%}")
    print(f"建议: {position_result['recommendation']}")
    
    # 3. 综合应用
    print("\n【测试3】综合应用")
    print("-" * 80)
    
    integrated = decision.integrated_methods.optimize_portfolio_with_research(
        stocks_data,
        features=['momentum', 'value', 'quality']
    )
    
    print("综合投资组合建议:")
    for stock, weight in integrated['integrated_recommendation']['weights'].items():
        print(f"  {stock}: {weight:.2%}")
    
    print(f"\n风险等级: {integrated['integrated_recommendation']['risk_level']}")
    print(f"综合置信度: {integrated['integrated_recommendation']['confidence']:.2%}")
    
    print("\n" + "=" * 80)
    print("论文方法集成演示完成！")
    print("=" * 80)


if __name__ == "__main__":
    demo_research_integration()
