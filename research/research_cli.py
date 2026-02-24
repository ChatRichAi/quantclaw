"""
QuantClaw Research CLI - 研究模块命令行工具
管理论文、特征、A/B测试的一站式CLI
"""

import argparse
import sys
import json
from pathlib import Path
from datetime import datetime

sys.path.insert(0, '/Users/oneday/.openclaw/workspace/quantclaw')

from research.arxiv_crawler import ArxivPaperCrawler, PaperAnalyzer
from research.advanced_features import AdvancedResearchFeatures, EnhancedPerceptionLayer
from research.ab_testing_framework import PaperValidationFramework


def cmd_fetch(args):
    """抓取最新论文"""
    print("=" * 80)
    print("QuantClaw Research - 抓取arXiv论文")
    print("=" * 80)
    
    crawler = ArxivPaperCrawler()
    papers = crawler.fetch_recent_papers(
        max_results=args.max_results,
        days_back=args.days
    )
    
    print(f"\n成功抓取 {len(papers)} 篇相关论文")
    
    if papers and args.analyze:
        print("\n开始自动分析...")
        analyzer = PaperAnalyzer()
        analyzer.batch_analyze(crawler, limit=args.max_results)
        print("分析完成！")
    
    # 显示统计
    stats = crawler.get_statistics()
    print(f"\n数据库状态:")
    print(f"  总论文数: {stats['total_papers']}")
    print(f"  待分析: {stats['by_status'].get('pending', 0)}")
    print(f"  已分析: {stats['by_status'].get('analyzed', 0)}")


def cmd_list(args):
    """列出论文"""
    crawler = ArxivPaperCrawler()
    
    if args.status:
        papers = crawler.get_papers_by_status(args.status)
    elif args.keyword:
        papers = crawler.search_papers(args.keyword)
    else:
        # 默认显示最近10篇
        papers = crawler.get_papers_by_status('analyzed')[:10]
    
    print("=" * 80)
    print(f"论文列表 ({len(papers)} 篇)")
    print("=" * 80)
    
    for i, p in enumerate(papers[:args.limit], 1):
        print(f"\n{i}. {p['title'][:60]}...")
        print(f"   ID: {p['arxiv_id']}")
        print(f"   日期: {p['published_date']}")
        print(f"   分类: {p['primary_category']}")
        if p.get('integration_potential'):
            print(f"   可集成: {p['integration_potential']} | "
                  f"难度: {p['implementation_difficulty']} | "
                  f"收益: {p['expected_benefit']}")
        print(f"   链接: {p['url']}")


def cmd_view(args):
    """查看论文详情"""
    crawler = ArxivPaperCrawler()
    papers = crawler.search_papers(args.arxiv_id)
    
    if not papers:
        print(f"未找到论文: {args.arxiv_id}")
        return
    
    p = papers[0]
    print("=" * 80)
    print(p['title'])
    print("=" * 80)
    print(f"\n作者: {p['authors']}")
    print(f"日期: {p['published_date']}")
    print(f"分类: {p['categories']}")
    print(f"链接: {p['url']}")
    print(f"PDF: {p['pdf_url']}")
    
    print("\n摘要:")
    print("-" * 80)
    print(p['abstract'])
    
    if p.get('notes'):
        print("\n研究笔记:")
        print("-" * 80)
        print(p['notes'])


def cmd_update(args):
    """更新论文分析"""
    crawler = ArxivPaperCrawler()
    
    updates = {}
    if args.integration:
        updates['integration_potential'] = args.integration
    if args.difficulty:
        updates['implementation_difficulty'] = args.difficulty
    if args.benefit:
        updates['expected_benefit'] = args.benefit
    if args.status:
        updates['status'] = args.status
    if args.notes:
        updates['notes'] = args.notes
    if args.code is not None:
        updates['code_available'] = args.code
    
    if updates:
        crawler.update_paper_analysis(args.arxiv_id, **updates)
        print(f"已更新论文: {args.arxiv_id}")
    else:
        print("未提供更新内容")


def cmd_test_features(args):
    """测试高级特征"""
    import yfinance as yf
    
    print("=" * 80)
    print("QuantClaw Research - 高级特征测试")
    print("=" * 80)
    
    print(f"\n获取 {args.ticker} 数据...")
    df = yf.download(args.ticker, period=args.period, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0].lower().replace(' ', '_') for c in df.columns]
    else:
        df.columns = [c.lower().replace(' ', '_') for c in df.columns]
    
    print(f"数据点数: {len(df)}")
    
    # 计算高级特征
    adv = AdvancedResearchFeatures()
    features = adv.calculate_all_advanced_features(df)
    
    print("\n" + "=" * 80)
    print("高级特征计算结果:")
    print("=" * 80)
    
    for name, value in features.items():
        desc = adv.feature_descriptions.get(name, '')
        bar = "█" * int(value * 20)
        print(f"\n{name:25s}: {value:.4f}")
        print(f"  {desc}")
        print(f"  [{'█' * int(value * 20):20s}]")


def cmd_ab_test(args):
    """运行A/B测试"""
    print("=" * 80)
    print("QuantClaw Research - A/B测试")
    print("=" * 80)
    print("\n对比: 基准方法 vs 高级研究特征")
    print(f"测试股票: {', '.join(args.stocks[:5])}...")
    print()
    
    framework = PaperValidationFramework(test_stocks=args.stocks)
    results = framework.run_full_comparison()
    
    if 'error' in results:
        print(f"错误: {results['error']}")
        return
    
    print("\n" + "=" * 80)
    print("测试结果:")
    print("=" * 80)
    
    for metric, stats in results['improvements'].items():
        print(f"\n{metric}:")
        print(f"  平均提升: {stats['mean']*100:+.2f}%")
        print(f"  正向比例: {stats['percent_positive']*100:.1f}%")


def cmd_export(args):
    """导出数据"""
    crawler = ArxivPaperCrawler()
    
    output_path = Path(args.output).expanduser()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    crawler.export_to_json(str(output_path))
    print(f"数据已导出到: {output_path}")


def cmd_stats(args):
    """显示统计"""
    crawler = ArxivPaperCrawler()
    stats = crawler.get_statistics()
    
    print("=" * 80)
    print("QuantClaw Research - 数据库统计")
    print("=" * 80)
    
    print(f"\n总论文数: {stats['total_papers']}")
    print(f"最近7天新增: {stats['recent_7days']}")
    
    print("\n按状态分布:")
    for status, count in stats['by_status'].items():
        print(f"  {status}: {count}")
    
    print("\n按类别分布:")
    for cat, count in sorted(stats['by_category'].items(), key=lambda x: -x[1])[:5]:
        print(f"  {cat}: {count}")


def main():
    parser = argparse.ArgumentParser(
        description='QuantClaw Research CLI - 学术论文研究工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 抓取最新论文
  python research_cli.py fetch --max-results 50 --analyze
  
  # 查看论文列表
  python research_cli.py list --status analyzed --limit 20
  
  # 测试高级特征
  python research_cli.py test-features AAPL
  
  # 运行A/B测试
  python research_cli.py ab-test --stocks AAPL MSFT NVDA
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    # fetch
    fetch_parser = subparsers.add_parser('fetch', help='抓取最新论文')
    fetch_parser.add_argument('--max-results', type=int, default=50, help='最大抓取数量')
    fetch_parser.add_argument('--days', type=int, default=7, help='抓取最近几天的论文')
    fetch_parser.add_argument('--analyze', action='store_true', help='自动分析新论文')
    
    # list
    list_parser = subparsers.add_parser('list', help='列出论文')
    list_parser.add_argument('--status', choices=['pending', 'analyzed', 'implementing', 'integrated'], 
                            help='按状态筛选')
    list_parser.add_argument('--keyword', help='关键词搜索')
    list_parser.add_argument('--limit', type=int, default=10, help='显示数量')
    
    # view
    view_parser = subparsers.add_parser('view', help='查看论文详情')
    view_parser.add_argument('arxiv_id', help='论文arXiv ID')
    
    # update
    update_parser = subparsers.add_parser('update', help='更新论文分析')
    update_parser.add_argument('arxiv_id', help='论文arXiv ID')
    update_parser.add_argument('--integration', choices=['perception', 'cognition', 'decision', 'risk'],
                              help='可集成模块')
    update_parser.add_argument('--difficulty', choices=['easy', 'medium', 'hard'],
                              help='实现难度')
    update_parser.add_argument('--benefit', choices=['Low', 'Medium', 'High'],
                              help='预期收益')
    update_parser.add_argument('--status', choices=['pending', 'analyzed', 'implementing', 'integrated'],
                              help='状态')
    update_parser.add_argument('--notes', help='研究笔记')
    update_parser.add_argument('--code', type=bool, help='是否有开源代码')
    
    # test-features
    test_parser = subparsers.add_parser('test-features', help='测试高级特征')
    test_parser.add_argument('ticker', help='股票代码')
    test_parser.add_argument('--period', default='3mo', help='数据周期')
    
    # ab-test
    ab_parser = subparsers.add_parser('ab-test', help='运行A/B测试')
    ab_parser.add_argument('--stocks', nargs='+', 
                          default=['AAPL', 'MSFT', 'NVDA', 'TSLA', 'JPM'],
                          help='测试股票列表')
    
    # export
    export_parser = subparsers.add_parser('export', help='导出数据')
    export_parser.add_argument('--output', default='~/quantclaw/research_export.json',
                              help='输出文件路径')
    
    # stats
    subparsers.add_parser('stats', help='显示统计信息')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # 执行命令
    commands = {
        'fetch': cmd_fetch,
        'list': cmd_list,
        'view': cmd_view,
        'update': cmd_update,
        'test-features': cmd_test_features,
        'ab-test': cmd_ab_test,
        'export': cmd_export,
        'stats': cmd_stats,
    }
    
    if args.command in commands:
        commands[args.command](args)
    else:
        print(f"未知命令: {args.command}")


if __name__ == '__main__':
    main()
