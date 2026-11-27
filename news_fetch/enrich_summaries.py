#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 article_excerpts.json 的正文事实，为 news.json 全部条目补全中英文摘要。"""
import json

S = {
"https://www.bloomberg.com/news/articles/2026-11-09/chinese-producer-inflation-soars-to-5-7-for-post-covid-era-high": (
"China's producer prices rose 5.7% in October from a year earlier, the fastest since June 2022 and above the 5.3% median forecast, as higher energy costs extended the pickup to a third month, National Bureau of Statistics data showed.",
"中国10月工业品出厂价格（PPI）同比上涨5.7%，高于9月的5%和市场预期的5.3%，为2022年6月以来最快涨幅。国家统计局数据显示，能源成本上升推动PPI连续第三个月回升。"),
"https://www.bloomberg.com/news/articles/2026-11-09/philippine-economy-slows-further-adding-to-pressure-on-marcos": (
"Philippine GDP grew 2.1% in the third quarter from a year earlier, slower than the 2.4% pace in the prior quarter and well below the 3.1% median estimate, marking a fifth straight quarter of unexpected slowdown on weak farm output and high energy costs.",
"菲律宾第三季度GDP同比增长2.1%，低于第二季度的2.4%和市场预期的3.1%，连续第五个季度意外放缓。农业产出疲弱、能源成本高企及厄尔尼诺持续拖累这个亚洲表现最差的经济体之一。"),
"https://www.bloomberg.com/news/articles/2026-11-09/china-s-cheap-domestic-gas-curbs-lng-buying-as-winter-nears": (
"China's weakening domestic natural gas prices are curbing the world's biggest importer's appetite for costly seaborne LNG, potentially freeing up cargoes for Europe and other Asian markets during the winter peak.",
"中国国内天然气价格走弱，抑制这个全球最大进口国对高价海运LNG的需求，冬季用气高峰期间可能释放部分货源给欧洲和其他亚洲市场。"),
"https://www.bloomberg.com/news/articles/2026-11-08/gold-holds-decline-as-us-jobs-data-fan-december-rate-hike-bets": (
"Gold traded around $4,070 an ounce after falling 0.4% on Friday, as October job growth surged and unemployment edged lower, reinforcing bets the Federal Reserve will raise rates in December; consumer sentiment rose to a three-month high.",
"美国10月就业增长强劲、失业率小幅下降，强化了美联储12月加息的预期；金价周五下跌0.4%后，在每盎司约4070美元附近维持跌势。11月初消费者信心升至三个月高位。"),
"https://www.bloomberg.com/news/articles/2026-11-08/ai-slump-revives-asia-s-forgotten-trades-from-china-to-india": (
"The unraveling of the AI trade after the US midterm elections is forcing investors to rethink their Asia playbook, reviving demand for out-of-favor Chinese and Indian stocks and companies poised to benefit from easing inflation and trade tensions.",
"美国中期选举后AI交易瓦解，迫使投资者重新审视亚洲布局，对中国和印度此前不受青睐的股票以及受益于通胀和贸易紧张缓和的公司的需求回升。Aberdeen Investments看好印度、越南等内需驱动的市场，并认为中国科技股有上行空间。"),
"https://www.bloomberg.com/news/articles/2026-11-06/thailand-inflation-accelerates-to-3-9-breaching-bot-target": (
"Thailand's consumer price index rose 3.9% in October from a year earlier, up from 2.82% in September and far above the 3.33% median forecast, breaching the Bank of Thailand's 1%-3% target range.",
"泰国10月CPI同比上涨3.9%，高于9月的2.82%和3.33%的市场预期中值，突破泰国央行1%至3%的目标区间。商务部数据显示通胀明显加速。"),
"https://www.bloomberg.com/news/articles/2026-11-05/el-nino-pushes-asia-rice-prices-to-2-year-high-threatening-inflation": (
"Asian rice prices climbed near a two-year high as drier-than-usual weather threatened crops in growers such as India, with the USDA forecasting the first decline in global production in over a decade this season.",
"亚洲大米价格升至近两年高位。主产区天气较常年干燥，威胁印度等主要出口国的收成；美国农业部预计本季全球产量将出现十多年来首次下降，推升地区食品通胀风险。"),
"https://www.bloomberg.com/news/articles/2026-11-05/stock-market-today-dow-s-p-live-updates": (
"The Nasdaq 100 rose 1.35% and a gauge of chip stocks jumped 4.2%, lifting the S&P 500 after a rout, though most S&P 500 firms fell and doubts about AI spending lingered.",
"美股在经历抛售后反弹，纳斯达克100指数上涨1.35%，芯片股指数跃升4.2%，带动标普500走高，尽管成份股多数下跌，围绕AI支出的疑虑仍未消散。"),
"https://www.scmp.com/business/companies/article/3373556/tiger-brokers-targets-hong-kong-growth-beijing-curbs-overseas-stock-trading": (
"Tiger Brokers is expanding in Hong Kong to offset Beijing's crackdown on unauthorized cross-border stock trading, with its CFO saying local clients are driving strong user growth.",
"老虎证券正通过拓展香港业务，抵消北京整治未授权跨境股票交易的影响。公司集团首席财务官兼香港CEO曾表示，香港本地客户推动用户强劲增长，整体客户增长依然非常强劲。"),
"https://www.scmp.com/economy/article/3373348/china-squeeze-narrative-trade-surplus-belies-reality-top-official-says": (
"Speaking at the CIIE opening in Shanghai, a senior Chinese official said China has never deliberately pursued a trade surplus, attributing it to the country's supply-chain position and comparative advantages; foreign firms accounted for 27% of exports and 16% of the surplus in 2025.",
"一位中国高层官员在上海进博会开幕式上表示，中国从未刻意追求贸易顺差，顺差源于中国在全球供应链中的地位和比较优势。2025年外资企业占中国出口的27%、贸易顺差的16%。他表示：\"顺差在中国，利益由各方共享。\""),
"https://www.scmp.com/economy/policy/article/3373263/chinese-exporters-see-respite-beijing-curbs-yuan-rise-amid-looming-record-surplus": (
"The People's Bank of China raised the foreign exchange reserve requirement ratio to curb the yuan's rally, giving exporters a reprieve by partly easing appreciation pressure driven by the country's huge trade surplus.",
"中国人民银行上调外汇存款准备金率，以抑制人民币持续升值，为出口商带来喘息。分析人士称，此举将部分缓解由中国巨额贸易顺差推动的升值动能。"),
"https://www.scmp.com/economy/china-economy/article/3373265/guangdong-pins-consumption-revival-hopes-tourism-health-care-children-and-elderly": (
"Guangdong, China's most populous province, unveiled a wide-ranging plan to revive consumer spending through schemes to encourage household purchases, attract overseas visitors and roll out AI-powered products.",
"中国人口第一大省广东公布范围广泛的促消费方案，通过鼓励居民购置、吸引海外游客和推广人工智能产品等措施，提振国内消费这一中国经济的主要挑战。"),
"https://www.scmp.com/economy/article/3372989/roll-sleeves-action-chinas-laggard-regions-scramble-beijings-gdp-targets": (
"A Chinese coastal province that grew slower than the national average has vowed an all-out effort to lift development, a sign of mounting pressure on laggard regions after Beijing stressed annual economic targets at the fifth plenum.",
"一个增速低于全国平均水平的沿海省份誓言全力振兴发展。这显示在上周二十届五中全会强调年度经济目标后，落后地区面临的压力加大。"),
"https://www.scmp.com/business/money/markets-investing/article/3373078/wait-and-see-hong-kongs-private-home-sales-drop-interest-rates-are-tipped-rise": (
"Hong Kong's primary and secondary private home sales fell in October from the previous month as buyers turned cautious ahead of an expected year-end interest rate increase.",
"香港10月一二手私人住宅成交环比下降，因市场预期年底前利率将上调，买家转持观望态度。"),
"https://www.scmp.com/business/markets/article/3372736/has-hong-kongs-ipo-boom-hit-wall-or-year-end-rush-still-come": (
"Hong Kong's IPO momentum cooled sharply in the fourth quarter amid market volatility and tighter regulatory scrutiny, but industry players say a year-end rush of listings could still secure the city a top-three global ranking.",
"香港IPO势头在第四季度明显降温，受市场波动和监管审查趋严影响；但业内人士称，年底的上市冲刺仍可能帮助香港保住全球IPO市场前三的位置。"),
"https://www.scmp.com/business/markets/article/3373015/hkex-extends-overnight-derivatives-trading-hong-kong-chases-global-market-flow": (
"Hong Kong Exchanges and Clearing will push back the closing bell for its after-hours derivatives market by 75 minutes from next year, moving toward round-the-clock trading to attract global flows.",
"港交所宣布自明年起将收市后衍生品交易时段的收盘时间延后75分钟，向全天候交易再进一步，以吸引全球资金流。"),
"https://www.nytimes.com/2026/11/06/opinion/nasdaq-tech-stocks-ai-bubble-dot-com-bust.html": (
"The tech-heavy Nasdaq fell more than 5% on Thursday, and two former Biden economic advisers warn in this opinion piece that an AI-driven boom gone into reverse could hit the broader economy.",
"以科技股为主的纳斯达克指数周四下跌逾5%。两位前拜登政府经济顾问撰文警告，若AI驱动的繁荣逆转，可能波及更广泛的经济。"),
"https://www.nytimes.com/2026/11/05/business/stocks-midterms-artificial-intelligence.html": (
"The S&P 500 posted its worst daily decline since April 2025 and the Nasdaq entered correction territory as midterm results renewed anxiety about the durability of the AI build-out.",
"中期选举结果重新引发对AI建设可持续性的担忧，标普500指数创2025年4月以来最大单日跌幅，纳斯达克指数进入回调区间。科技股遭抛售，回吐选后涨幅。"),
"https://www.nytimes.com/2026/11/04/business/dealbook/business-fallout-blue-wave.html": (
"DealBook examines the business fallout from a Democratic sweep; Berenberg economist Holger Schmieding said the vote shows the political pendulum swinging against Trump policies, which could affect sectors such as fossil fuels and AI.",
"DealBook专栏分析民主党大胜带来的商业影响。贝伦贝格经济学家霍尔格·施米丁表示，选举显示政治钟摆正转向反对特朗普政策，可能影响化石燃料和人工智能等被认为受特朗普青睐的行业的企业决策。"),
"https://www.nytimes.com/2026/11/02/us/politics/midterm-election-polls-trump-economy-immigration.html": (
"In interviews with 28,000 voters, the economy consistently ranked as the top issue; every Times/Siena poll in 2026 found it was voters' single biggest driver.",
"在走访2.8万名选民后，经济仍是本次中期选举的首要议题。2026年每次《纽约时报》/锡耶纳学院民调都显示，经济是选民投票的最大动因。"),
"https://www.cnn.com/2026/11/06/economy/us-jobs-report-october": (
"The US economy added 165,000 jobs in October and the unemployment rate fell to 4.1% from 4.2%, far above the 65,000 consensus, in a strong rebuttal to fears of a meaningful slowdown.",
"美国10月新增非农就业16.5万人，远超市场预期的6.5万人；失业率从4.2%降至4.1%。这份就业报告有力反驳了经济将明显放缓的担忧。"),
"https://edition.cnn.com/2026/11/05/economy/data-center-texas-election": (
"Voters' backlash against data centers is now producing economic consequences and could disrupt a key growth engine, though a slowdown in AI data-center building might also curb overheated growth and questionable business models.",
"选民对数据中心的反对浪潮正带来经济后果，可能冲击美国经济的关键增长引擎。不过，AI数据中心建设放缓也可能抑制过热增长、缓解通胀反弹，并约束部分受质疑的商业模式。"),
"https://www.cnn.com/2026/11/04/economy/economy-inflation-midterms-trump-democrats-republicans": (
"Americans feel even worse about the economy than they did two years ago, when they elected Trump and Republicans to fix it, explaining the Democratic swing in the midterms.",
"特朗普和共和党2024年因承诺修复经济而当选，但两年后美国人对经济的感受比当时更差，这正是此次中期选举民主党获胜的原因。"),
"https://edition.cnn.com/2026/11/02/economy/housing-market-midterm-elections": (
"Homebuilding has not kept pace with demand since the 2008 crash, elevated mortgage rates have pushed up monthly payments and prices keep hitting records, leaving housing affordability a key midterm issue.",
"自2008年金融危机以来，美国住房建设一直跟不上需求，高企的房贷利率推高了月供，房价则连月创下新高，住房可负担性因此成为中期选举前的关键议题。"),
"https://edition.cnn.com/2026/11/02/economy/trump-economic-scorecard-so-far-vis": (
"A scorecard of the bold promises Donald Trump made on the 2024 campaign trail to rapidly drive down the cost of living and transform the US economy.",
"2024年竞选期间，特朗普向选民作出多项承诺，包括迅速压低生活成本、改造美国经济。本文逐项盘点这些经济承诺的兑现进展。"),
"https://www.cnn.com/2026/10/29/economy/us-economy-pce-inflation-gdp": (
"The last major data before the midterms showed stronger growth but stubbornly high inflation, with PCE price data in line with expectations and reinforcing the case for a Federal Reserve rate hike.",
"中期选举前最后一份主要经济数据显示，美国经济增长走强，但通胀依然顽固。PCE物价数据符合预期，强化了美联储加息的理由。"),
"https://www.nbcnews.com/business/economy/us-added-jobs-october-risks-stagnation-rcna607812": (
"The US added 165,000 jobs in October and unemployment fell to 4.1%; manufacturing added 19,000 positions, taking the sector's gains above 100,000 since its December 2025 low, in a sign of labor-market stability.",
"美国10月新增就业16.5万人，失业率降至4.1%，延续接近历史低位的纪录。制造业当月新增1.9万个岗位，自2025年12月低点以来累计增加逾10万个，显示劳动力市场保持稳定。"),
"https://www.nbcnews.com/politics/2026-election/democrats-affordability-promise-midterms-trump-rcna607409": (
"Democrats won historic victories on a pledge to make life more affordable, the same promise that swept Trump to power in 2024, leaving open whether they can deliver cheaper groceries, gas and manufacturing jobs.",
"民主党凭\"让生活更可负担\"的承诺赢得历史性胜利，而特朗普2024年也以同样承诺当选，曾承诺降低食品价格、把汽油降至每加仑2美元以下并创造制造业岗位。民主党能否兑现仍是未知数。"),
"https://www.nbcnews.com/nightly-news/video/goldman-sachs-ceo-u-s-economy-is-doing-well-272144453775": (
"Goldman Sachs CEO David Solomon says the US economy is doing well despite certain headwinds and that he is excited about what AI can mean for businesses and people's longevity.",
"高盛CEO戴维·所罗门在NBC《Business in America》访谈中表示，尽管存在一些不利因素，美国经济表现良好；他对AI为企业带来的机遇以及人类寿命延长感到兴奋。"),
"https://www.nbcnews.com/world/asia/china-economy-q3-gdp-robust-exports-domestic-weakness-rcna604285": (
"China's export- and tech-driven growth model has produced limited job creation and broad income gains, with risks from AI-driven labor displacement and rising protectionism, BNP Paribas Asset Management strategist Ecaterina Bigos said.",
"法国巴黎银行资产管理公司策略师比戈斯表示，中国依赖出口、高度技术驱动的增长模式创造的就业和广泛收入增长有限，AI导致的劳动力替代风险持续上升，同时面临日益加剧的保护主义压力。"),
}


def main():
    news = json.load(open("news.json", encoding="utf-8"))
    total = 0
    for sec in news["sections"]:
        for it in sec["items"]:
            en, zh = S[it["url"]]
            it["summary"] = en
            it["summary_zh"] = zh
            total += 1
    json.dump(news, open("news.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("updated", total)


if __name__ == "__main__":
    main()
