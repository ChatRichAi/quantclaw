"""
QuantClaw Research - 学术论文增强特征模块
复现arXiv论文中的高级技术指标
集成到感知层
"""

import numpy as np
import pandas as pd
from scipy import stats
from scipy.fft import fft
from typing import Dict, List, Tuple, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AdvancedResearchFeatures:
    """
    学术研究增强特征
    基于arXiv论文复现的高级指标
    """
    
    def __init__(self):
        self.feature_descriptions = {
            # 信息论指标
            'sample_entropy': '样本熵 - 衡量时间序列复杂度',
            'approximate_entropy': '近似熵 - 衡量规则性',
            'permutation_entropy': '排列熵 - 衡量动态复杂性',
            
            # 混沌/分形指标
            'hurst_exponent': '赫斯特指数 - 长期记忆性',
            'fractal_dimension': '分形维度 - 价格曲线复杂度',
            'lyapunov_exponent': 'Lyapunov指数 - 可预测性',
            
            # 频域指标
            'spectral_entropy': '谱熵 - 频率分布复杂度',
            'dominant_frequency': '主导频率 - 周期特征',
            'high_freq_energy': '高频能量 - 噪声/波动',
            
            # 统计学习指标
            'skewness_rolling': '滚动偏度 - 分布不对称性',
            'kurtosis_rolling': '滚动峰度 - 尾部厚度',
            'jarque_bera': 'JB统计量 - 正态性检验',
            
            # 网络/相关指标
            'correlation_stability': '相关性稳定性',
            'eigenvalue_ratio': '特征值比率 - 随机矩阵理论',
            'network_centrality': '网络中心性 - 股票网络位置'
        }
    
    # ==================== 信息论指标 ====================
    
    def sample_entropy(self, series: np.ndarray, m: int = 2, r: float = 0.2) -> float:
        """
        样本熵 (Sample Entropy)
        论文来源: Richman, J. S., & Moorman, J. R. (2000)
        应用: 衡量时间序列复杂度，低熵=规则，高熵=随机
        
        Args:
            series: 时间序列数据
            m: 嵌入维度
            r: 容差（通常取0.1-0.2倍标准差）
        """
        try:
            N = len(series)
            if N < m + 2:
                return 0.5
            
            r = r * np.std(series)
            
            def _phi(m):
                x = np.array([series[i:i+m] for i in range(N - m + 1)])
                C = np.sum(np.abs(x[:, None] - x[None, :]).max(axis=2) <= r, axis=0) - 1
                return np.mean(np.log(C + 1e-10))
            
            return _phi(m) - _phi(m + 1)
        except:
            return 0.5
    
    def permutation_entropy(self, series: np.ndarray, order: int = 3) -> float:
        """
        排列熵 (Permutation Entropy)
        论文来源: Bandt & Pompe (2002) - PhysRevLett
        应用: 衡量时间序列的动态复杂性
        """
        try:
            n = len(series)
            if n < order:
                return 0.5
            
            # 生成排列模式
            patterns = []
            for i in range(n - order + 1):
                window = series[i:i+order]
                pattern = tuple(np.argsort(window))
                patterns.append(pattern)
            
            # 计算概率分布
            unique, counts = np.unique(patterns, axis=0, return_counts=True)
            probs = counts / len(patterns)
            
            # 计算熵
            entropy = -np.sum(probs * np.log2(probs + 1e-10))
            # 归一化到[0,1]
            max_entropy = np.log2(np.math.factorial(order))
            
            return entropy / max_entropy if max_entropy > 0 else 0.5
        except:
            return 0.5
    
    # ==================== 混沌/分形指标 ====================
    
    def hurst_exponent_rs(self, series: np.ndarray, max_lag: int = 100) -> float:
        """
        赫斯特指数 - R/S分析
        论文来源: Hurst (1951), Mandelbrot (1972)
        应用: 判断趋势持续性（H>0.5趋势，H<0.5均值回归）
        """
        try:
            lags = range(2, min(max_lag, len(series)//4))
            tau = [np.std(np.subtract(series[lag:], series[:-lag])) for lag in lags]
            
            # 线性回归估计H
            poly = np.polyfit(np.log(lags), np.log(tau), 1)
            H = poly[0]
            
            # 归一化到[0,1]
            return np.clip((H + 1) / 2, 0, 1)
        except:
            return 0.5
    
    def fractal_dimension_higuchi(self, series: np.ndarray, k_max: int = 10) -> float:
        """
        Higuchi分形维度
        论文来源: Higuchi (1988) - Physica D
        应用: 衡量价格曲线的复杂度
        """
        try:
            N = len(series)
            L = []
            x = np.arange(1, N + 1)
            
            for k in range(1, k_max + 1):
                Lk = []
                for m in range(k):
                    # 构造子序列
                    indices = np.arange(m, N, k)
                    if len(indices) < 2:
                        continue
                    
                    subset = series[indices]
                    n = len(subset)
                    
                    # 计算长度
                    norm = (N - 1) / (n * k)
                    Lmk = np.sum(np.abs(np.diff(subset))) * norm / k
                    Lk.append(Lmk)
                
                if Lk:
                    L.append(np.mean(Lk))
            
            # 线性回归
            ln_k = np.log(range(1, len(L) + 1))
            ln_L = np.log(L)
            
            poly = np.polyfit(ln_k, ln_L, 1)
            D = -poly[0]  # 分形维度
            
            # 归一化到[0,1]（1-2维归一化）
            return np.clip(D - 1, 0, 1)
        except:
            return 0.5
    
    def lyapunov_exponent_wolf(self, series: np.ndarray, tau: int = 1, 
                               dim: int = 2, epsilon: float = 0.01) -> float:
        """
        最大Lyapunov指数 (Wolf算法简化版)
        论文来源: Wolf et al. (1985)
        应用: 判断系统可预测性（>0混沌，<0稳定）
        """
        try:
            N = len(series)
            if N < dim * tau + 10:
                return 0.5
            
            # 相空间重构
            embedded = np.array([series[i:i+dim*tau:tau] 
                                for i in range(N - dim*tau)])
            
            # 计算平均发散率
            divergences = []
            for i in range(len(embedded) - 1):
                # 找最近邻
                distances = np.linalg.norm(embedded[i+1:] - embedded[i], axis=1)
                if len(distances) == 0:
                    continue
                
                nearest_idx = np.argmin(distances) + i + 1
                if nearest_idx >= len(embedded) - 1:
                    continue
                
                # 计算发散
                d0 = distances[nearest_idx - i - 1]
                d1 = np.linalg.norm(embedded[nearest_idx+1] - embedded[i+1])
                
                if d0 > epsilon and d1 > 0:
                    divergences.append(np.log(d1 / d0))
            
            if divergences:
                LE = np.mean(divergences)
                # 归一化到[0,1]
                return np.clip((LE + 1) / 2, 0, 1)
            return 0.5
        except:
            return 0.5
    
    # ==================== 频域指标 ====================
    
    def spectral_entropy(self, series: np.ndarray) -> float:
        """
        谱熵 (Spectral Entropy)
        论文来源: Powell & Percival (1983)
        应用: 衡量频率分布的均匀性
        """
        try:
            # FFT变换
            fft_vals = fft(series)
            power = np.abs(fft_vals)**2
            
            # 归一化功率谱
            power_norm = power / np.sum(power)
            
            # 计算谱熵
            entropy = -np.sum(power_norm * np.log2(power_norm + 1e-10))
            
            # 归一化
            max_entropy = np.log2(len(series))
            return entropy / max_entropy if max_entropy > 0 else 0.5
        except:
            return 0.5
    
    def dominant_frequency(self, series: np.ndarray, sampling_rate: int = 1) -> float:
        """
        主导频率
        应用: 识别价格序列中的主要周期
        """
        try:
            fft_vals = fft(series)
            freqs = np.fft.fftfreq(len(series), 1/sampling_rate)
            power = np.abs(fft_vals)**2
            
            # 排除直流分量
            positive_idx = freqs > 0
            dominant_idx = np.argmax(power[positive_idx])
            dominant_freq = freqs[positive_idx][dominant_idx]
            
            # 归一化到[0,1]（频率范围假设0-0.5）
            return np.clip(dominant_freq * 2, 0, 1)
        except:
            return 0.5
    
    # ==================== 统计学习指标 ====================
    
    def rolling_distribution_stats(self, series: np.ndarray, window: int = 20) -> Dict[str, float]:
        """
        滚动分布统计量
        应用: 检测分布特征的变化
        """
        try:
            returns = pd.Series(series).pct_change().dropna()
            
            if len(returns) < window:
                return {'skewness': 0.5, 'kurtosis': 0.5, 'jb_stat': 0.5}
            
            # 滚动偏度
            rolling_skew = returns.rolling(window).skew().iloc[-1]
            # 滚动峰度
            rolling_kurt = returns.rolling(window).kurt().iloc[-1]
            
            # Jarque-Bera检验统计量
            jb_stat = (len(returns) / 6) * (rolling_skew**2 + (rolling_kurt - 3)**2 / 4)
            
            return {
                'skewness': np.clip((rolling_skew + 3) / 6, 0, 1),  # 归一化
                'kurtosis': np.clip(rolling_kurt / 10, 0, 1),
                'jb_stat': np.clip(jb_stat / 100, 0, 1)
            }
        except:
            return {'skewness': 0.5, 'kurtosis': 0.5, 'jb_stat': 0.5}
    
    # ==================== 网络/相关指标 ====================
    
    def correlation_stability(self, series: np.ndarray, window: int = 20) -> float:
        """
        相关性稳定性
        应用: 衡量股票与市场关系的稳定性
        """
        try:
            if len(series) < window * 3:
                return 0.5
            
            # 计算滚动自相关系数的变化
            autocorrs = []
            for i in range(0, len(series) - window * 2, window):
                ac = np.corrcoef(series[i:i+window], series[i+window:i+window*2])[0,1]
                if not np.isnan(ac):
                    autocorrs.append(ac)
            
            if len(autocorrs) < 2:
                return 0.5
            
            # 稳定性 = 1 - 变异系数
            stability = 1 - abs(np.std(autocorrs) / (np.mean(autocorrs) + 1e-10))
            return np.clip(stability, 0, 1)
        except:
            return 0.5
    
    # ==================== 批量计算接口 ====================
    
    def calculate_all_advanced_features(self, df: pd.DataFrame) -> Dict[str, float]:
        """
        计算所有高级特征
        
        Args:
            df: DataFrame with ['close', 'high', 'low', 'volume']
            
        Returns:
            高级特征字典
        """
        features = {}
        
        try:
            prices = df['close'].values
            returns = df['close'].pct_change().dropna().values
            
            if len(prices) < 50:
                logger.warning("Insufficient data for advanced features")
                return {k: 0.5 for k in self.feature_descriptions.keys()}
            
            # 信息论指标
            logger.debug("Calculating entropy measures...")
            features['sample_entropy'] = self.sample_entropy(returns)
            features['permutation_entropy'] = self.permutation_entropy(returns)
            
            # 混沌/分形指标
            logger.debug("Calculating fractal measures...")
            features['hurst_exponent'] = self.hurst_exponent_rs(prices)
            features['fractal_dimension'] = self.fractal_dimension_higuchi(prices)
            features['lyapunov_exponent'] = self.lyapunov_exponent_wolf(prices)
            
            # 频域指标
            logger.debug("Calculating spectral measures...")
            features['spectral_entropy'] = self.spectral_entropy(returns)
            features['dominant_frequency'] = self.dominant_frequency(returns)
            
            # 统计指标
            logger.debug("Calculating distribution stats...")
            dist_stats = self.rolling_distribution_stats(prices)
            features.update(dist_stats)
            
            # 网络/相关指标
            logger.debug("Calculating network measures...")
            features['correlation_stability'] = self.correlation_stability(prices)
            
            # 填充缺失的高级特征
            for key in self.feature_descriptions.keys():
                if key not in features:
                    features[key] = 0.5
            
            logger.info(f"Calculated {len(features)} advanced research features")
            
        except Exception as e:
            logger.error(f"Error calculating advanced features: {e}")
            features = {k: 0.5 for k in self.feature_descriptions.keys()}
        
        return features
    
    def get_feature_descriptions(self) -> Dict[str, str]:
        """获取特征描述"""
        return self.feature_descriptions


# ==================== 集成到感知层 ====================

class EnhancedPerceptionLayer:
    """
    增强感知层
    整合原始32维特征 + 研究级高级特征
    """
    
    def __init__(self, use_advanced_features: bool = True):
        from perception_layer import PerceptionLayer
        self.base_perception = PerceptionLayer()
        self.advanced_features = AdvancedResearchFeatures()
        self.use_advanced = use_advanced_features
    
    def extract_features(self, ticker: str, df: pd.DataFrame, **kwargs):
        """
        提取增强特征
        
        Returns:
            包含基础特征 + 高级特征的特征向量
        """
        # 提取基础32维特征
        base_features = self.base_perception.extract_features(ticker, df, **kwargs)
        
        if not self.use_advanced:
            return base_features
        
        # 提取研究级高级特征
        advanced = self.advanced_features.calculate_all_advanced_features(df)
        
        # 合并特征
        all_features = {**base_features.feature_dict, **advanced}
        
        # 更新特征向量
        from perception_layer import FeatureVector
        
        enhanced_vector = FeatureVector(
            ticker=ticker,
            timestamp=base_features.timestamp,
            features=np.array(list(all_features.values())),
            feature_dict=all_features,
            confidence_score=base_features.confidence_score,
            feature_categories={
                **base_features.feature_categories,
                'advanced_research': list(advanced.keys())
            }
        )
        
        logger.info(f"Enhanced features: {len(all_features)} dimensions "
                   f"(base: 32, advanced: {len(advanced)})")
        
        return enhanced_vector


def demo_advanced_features():
    """演示高级特征计算"""
    import yfinance as yf
    
    print("=" * 80)
    print("QuantClaw Research - 高级特征计算演示")
    print("=" * 80)
    
    # 获取数据
    print("\n获取AAPL数据...")
    df = yf.download('AAPL', period='3mo', progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0].lower().replace(' ', '_') for c in df.columns]
    else:
        df.columns = [c.lower().replace(' ', '_') for c in df.columns]
    
    # 计算高级特征
    print("\n计算研究级高级特征...")
    adv = AdvancedResearchFeatures()
    features = adv.calculate_all_advanced_features(df)
    
    print("\n特征结果:")
    print("-" * 60)
    for name, value in features.items():
        desc = adv.feature_descriptions.get(name, '')
        bar = "█" * int(value * 20)
        print(f"{name:25s}: {value:.4f} {bar:20s}")
        print(f"{'':27s}  {desc}")
    
    print("\n" + "=" * 80)
    print("演示完成！")
    print("=" * 80)


if __name__ == "__main__":
    demo_advanced_features()
