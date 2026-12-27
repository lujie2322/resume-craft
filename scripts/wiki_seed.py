#!/usr/bin/env python3
"""
Resume-Craft · Curated Knowledge Base & Enterprise Directory Seed (wiki_seed.py)
Provides structured non-job campus recruitment resources:
  - interview_qa: High-frequency campus interview Q&A & answer frameworks
  - experiences: Role-specific interview debriefs (Ops / Sales-BD / Marketing / FMCG MT / Big4 / SOE)
  - directories: Verified Fortune 500, Foreign Enterprises (955 WLB), SOEs, and Top Private Companies
  - guides: 2027 Campus Timeline, Online Test (SHL/Beisen/Xingce) & Automated Sync Playbook
"""

FORTUNE500_AND_WAIQI_COMPANIES = {
    "宝洁", "P&G", "联合利华", "Unilever", "欧莱雅", "L'Oreal", "玛氏", "Mars", "雀巢", "Nestle",
    "可口可乐", "百事", "PepsiCo", "达能", "亿滋", "嘉士伯", "百威", "微软", "Microsoft",
    "亚马逊", "Amazon", "AWS", "苹果", "Apple", "英特尔", "Intel", "英伟达", "NVIDIA", "AMD",
    "高通", "Qualcomm", "博世", "Bosch", "西门子", "Siemens", "SAP", "思爱普", "IBM", "甲骨文",
    "Oracle", "思科", "Cisco", "戴尔", "Dell", "惠普", "HP", "霍尼韦尔", "Honeywell", "施耐德",
    "ABB", "特斯拉", "Tesla", "宝马", "BMW", "奔驰", "大众", "沃尔沃", "强生", "辉瑞", "阿斯利康",
    "礼来", "默沙东", "诺华", "罗氏", "拜耳", "赛诺菲", "麦肯锡", "BCG", "贝恩", "普华永道", "PwC",
    "德勤", "Deloitte", "安永", "EY", "毕马威", "KPMG", "摩根大通", "高盛", "汇丰", "HSBC", "渣打",
    "花旗", "安联", "友邦", "宜家", "IKEA", "迪卡侬", "耐克", "Nike", "阿迪达斯", "LVMH", "开云",
    "资生堂", "雅诗兰黛", "PayPal", "eBay", "Airbnb", "Booking", "沃尔玛", "山姆", "星巴克",
    "中国石油", "中国石化", "国家电网", "中国建筑", "中国中铁", "中国铁建", "中国移动", "中国电信",
    "中国联通", "中国银行", "工商银行", "建设银行", "农业银行", "交通银行", "招商银行", "中国平安",
    "中国人寿", "中粮集团", "华润集团", "招商局集团", "中国邮政", "中信集团", "中国航空工业",
    "华为", "腾讯", "阿里巴巴", "字节跳动", "京东", "美团", "宁德时代", "比亚迪", "小米", "联想",
    "海尔", "美的", "格力", "吉利", "上汽", "一汽", "长安汽车", "顺丰", "海康威视", "大疆", "迈瑞医疗", "药明康德",
}

CURATED_OPEN_JOBS = [
    # Fortune 500 & 外企 2027 校招/实习官方直投通道
    {"company": "宝洁 P&G", "industry": "快消/世界500强", "nature": "外企", "batch": "27届秋招/暑期实习", "roles": "品牌管理(Brand)、销售管理(Sales/CBD)、供应链、财务、消费者洞察(CMK)", "city": "广州 / 北京 / 上海 / 全国", "startDate": "2026-08-20", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://www.pgcareers.com/cn/zh", "jdRaw": "世界500强快消黄埔军校，不限专业，极重领导力与宝洁八大问"},
    {"company": "欧莱雅 L'Oréal", "industry": "美妆快消/世界500强", "nature": "外企", "batch": "27届管理培训生/实习", "roles": "市场营销(Marketing)、电商运营(E-Commerce)、商业销售(Commercial)、人力资源", "city": "上海 / 北京 / 广州", "startDate": "2026-09-01", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://careers.loreal.com/", "jdRaw": "全球第一美妆集团，极看重社媒审美、内容运营与商业敏锐度"},
    {"company": "联合利华 Unilever", "industry": "快消/世界500强", "nature": "外企", "batch": "U家管培生/实习", "roles": "市场部管培生、客户发展(销售/电商)、供应链、财务、人力资源", "city": "上海 / 全国多地", "startDate": "2026-09-01", "deadline": "2026-12-30", "education": "本科及以上", "url": "https://careers.unilever.com/", "jdRaw": "外企955氛围代表，轮岗制管培，欢迎商科与社媒运营背景"},
    {"company": "玛氏 Mars", "industry": "食品快消/外企", "nature": "外企", "batch": "综合管理培训生/销售管培", "roles": "综合管理培训生(GMTP)、销售管培生、市场营销、电商运营", "city": "北京 / 上海 / 广州 / 成都", "startDate": "2026-09-05", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://careers.mars.com/cn/zh", "jdRaw": "德芙/箭牌/皇家宠物母公司，高WLB外企代表，薪资福利优厚"},
    {"company": "雀巢 Nestlé", "industry": "食品饮料/世界500强", "nature": "外企", "batch": "27届管培生/实习", "roles": "市场营销管培生、销售与电商管培生、商业分析、人力资源", "city": "北京 / 上海 / 广州", "startDate": "2026-09-10", "deadline": "2027-01-15", "education": "本科及以上", "url": "https://www.nestle.com.cn/jobs", "jdRaw": "全球最大食品企业，完善的轮岗与导师带教机制"},
    {"company": "亚马逊 Amazon / AWS", "industry": "科技/跨境电商/世界500强", "nature": "外企", "batch": "27届校招/日常实习", "roles": "大客户拓展(BD)、跨境卖家运营、市场营销、商业分析、云销售代表", "city": "北京 / 上海 / 深圳 / 成都", "startDate": "2026-09-01", "deadline": "招满即止", "education": "本科及以上", "url": "https://www.amazon.jobs/zh", "jdRaw": "外企科技巨头，全球开店业务与AWS均有大量商科/BD/运营校招与日常实习"},
    {"company": "微软 Microsoft", "industry": "科技/世界500强", "nature": "外企", "batch": "27届校招/实习", "roles": "客户经理(Account Manager)、技术销售、市场营销、产品经理、商务运营", "city": "北京 / 上海 / 苏州", "startDate": "2026-09-01", "deadline": "招满即止", "education": "本科及以上", "url": "https://careers.microsoft.com/", "jdRaw": "顶级WLB外企，看重英文沟通、商业洞察与AI工具应用能力"},
    {"company": "苹果 Apple", "industry": "消费电子/世界500强", "nature": "外企", "batch": "校招/实习", "roles": "零售与渠道运营、供应链项目管理、商业分析、市场营销", "city": "上海 / 北京 / 深圳", "startDate": "2026-09-15", "deadline": "招满即止", "education": "本科及以上", "url": "https://www.apple.com/careers/cn/", "jdRaw": "重视执行细节与跨部门协同，官网持续放出日常实习与应届岗位"},
    {"company": "博世 Bosch", "industry": "工业制造/汽车/世界500强", "nature": "外企", "batch": "27届校招/日常实习", "roles": "市场营销实习生、销售/大客户管理、项目管理、人力资源、商业分析", "city": "上海 / 苏州 / 无锡 / 北京", "startDate": "2026-09-01", "deadline": "2027-02-28", "education": "本科及以上", "url": "https://careers.bosch.cn/", "jdRaw": "德企WLB天花板之一，全年高频开放市场、运营、HR等带薪日常实习"},
    {"company": "西门子 Siemens", "industry": "工业科技/世界500强", "nature": "外企", "batch": "27届管培生/实习", "roles": "商业管培生(Commercial)、销售培训生、市场传播、数字运营、HR实习生", "city": "北京 / 上海 / 苏州 / 成都", "startDate": "2026-09-10", "deadline": "2027-02-28", "education": "本科及以上", "url": "https://jobs.siemens.com/", "jdRaw": "955外企标杆，管培项目轮岗清晰，欢迎经管类应届生"},
    {"company": "SAP 思爱普", "industry": "企业软件/外企", "nature": "外企", "batch": "27届校招/实习", "roles": "企业软件销售(Sales Academy)、方案顾问、市场营销、运营支持", "city": "上海 / 北京 / 成都 / 西安", "startDate": "2026-09-15", "deadline": "招满即止", "education": "本科及以上", "url": "https://jobs.sap.com/", "jdRaw": "全球ERP领导者，极佳WLB文化，Sales Academy面向商科应届生"},
    {"company": "强生 Johnson & Johnson", "industry": "医药健康/世界500强", "nature": "外企", "batch": "27届管培生/实习", "roles": "商业培训生(销售/市场)、电商运营、人力资源、财务领导力项目(FLDP)", "city": "上海 / 北京 / 广州 / 杭州", "startDate": "2026-09-01", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://careers.jnj.com/", "jdRaw": "跨国药企巨头，不限医学专业开放商业市场与职能管培生"},
    {"company": "阿斯利康 AstraZeneca", "industry": "生物医药/世界500强", "nature": "外企", "batch": "27届商业管培生/实习", "roles": "商业管培生、市场推广、数字化营销运营、医药大客户代表", "city": "上海 / 北京 / 广州 / 杭州 / 成都", "startDate": "2026-09-05", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://careers.astrazeneca.com/", "jdRaw": "外资药企在华头部企业，商科应届生进入门槛友好、培养体系完整"},
    {"company": "普华永道 PwC", "industry": "专业服务/四大", "nature": "外企", "batch": "27届校招/寒假实习", "roles": "审计、税务、管理咨询、风险咨询、数字化商业分析", "city": "北京 / 上海 / 深圳 / 广州 / 杭州 / 南京", "startDate": "2026-08-15", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://www.pwccn.com/zh/careers.html", "jdRaw": "不限专业，对工商管理/金融复合背景高度友好，简历镀金首选"},
    {"company": "德勤 Deloitte", "industry": "专业服务/四大", "nature": "外企", "batch": "27届校招/实习", "roles": "审计与鉴证、管理咨询、财务咨询、风险咨询、税务", "city": "北京 / 上海 / 深圳 / 广州 / 杭州 / 武汉", "startDate": "2026-08-20", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://www2.deloitte.com/cn/zh/careers.html", "jdRaw": "经管类高通过率名企通道，看重逻辑分析与团队协作"},
    {"company": "汇丰银行 HSBC", "industry": "外资银行/世界500强", "nature": "外企", "batch": "27届管培生/实习", "roles": "环球银行与市场、财富管理与个人银行管培生、商业银行客户经理", "city": "上海 / 北京 / 广州 / 深圳", "startDate": "2026-08-25", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://www.hsbc.com/careers", "jdRaw": "顶级外资行，金融/工商管理背景契合度极高，955工作节奏"},
    {"company": "宜家 IKEA", "industry": "零售家居/外企", "nature": "外企", "batch": "27届管培生/实习", "roles": "商业零售管培生、市场营销、电商与社媒运营、供应链管理", "city": "上海 / 北京 / 广州 / 成都 / 杭州", "startDate": "2026-09-15", "deadline": "2027-01-20", "education": "本科及以上", "url": "https://www.ikea.cn/cn/zh/this-is-ikea/work-with-us/", "jdRaw": "北欧高WLB文化，强调平等、人本与零售商业运营"},
    {"company": "迪卡侬 Decathlon", "industry": "运动零售/外企", "nature": "外企", "batch": "27届零售管培/电商运营", "roles": "零售商业管培生(门店经理方向)、电商运营、市场营销、供应链", "city": "上海 / 北京 / 深圳 / 杭州 / 南京 / 全国", "startDate": "2026-09-01", "deadline": "招满即止", "education": "本科及以上", "url": "https://recruitment.decathlon.com.cn/", "jdRaw": "法企运动巨头，晋升透明、重视一线业务经营与实战结果"},
    {"company": "耐克 Nike", "industry": "运动品牌/世界500强", "nature": "外企", "batch": "27届校招/实习", "roles": "品牌营销(Brand Marketing)、数字电商运营、商业规划(Merchandising)、销售", "city": "上海 / 北京", "startDate": "2026-09-10", "deadline": "2027-01-15", "education": "本科及以上", "url": "https://jobs.nike.com/", "jdRaw": "潮流品牌营销标杆，非常适合擅长小红书/短视频/内容创意的候选人"},
    {"company": "施耐德电气 Schneider", "industry": "能源工业/世界500强", "nature": "外企", "batch": "27届管培生/实习", "roles": "销售管培生、市场营销、商务运营、人力资源、供应链", "city": "北京 / 上海 / 深圳 / 武汉 / 西安", "startDate": "2026-09-01", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://careers.se.com/", "jdRaw": "法资500强，WLB口碑极佳，商科销售与市场岗位招录稳定"},
    # 头部优质民企 & 出海独角兽 & 央国企核心直投
    {"company": "安克创新 Anker", "industry": "消费电子出海/优质民企", "nature": "民企", "batch": "27届秋招/实习", "roles": "海外社媒运营、红人营销(KOL)、跨境电商运营、海外BD销售、品牌策划", "city": "深圳 / 长沙 / 北京 / 上海", "startDate": "2026-08-25", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://anker-in.jobs.feishu.cn/campus", "jdRaw": "中国消费电子出海龙头，极度欢迎懂AIGC、社媒内容、达人建联的商科生"},
    {"company": "影石创新 Insta360", "industry": "智能影像/出海民企", "nature": "民企", "batch": "27届秋招/日常实习", "roles": "内容营销、海外/国内社媒运营、达人合作(KOL)、海外销售、渠道拓展", "city": "深圳 / 上海 / 北京", "startDate": "2026-08-20", "deadline": "招满即止", "education": "本科及以上", "url": "https://insta360.jobs.feishu.cn/campus", "jdRaw": "全球全景相机第一，极度看重短视频/内容创作/网感与商业化落地"},
    {"company": "SHEIN 希音", "industry": "跨境电商/出海巨头", "nature": "民企", "batch": "27届校招/实习", "roles": "平台运营、商家招商BD、市场推广、社媒达人营销、商业分析", "city": "广州 / 深圳 / 上海 / 南京", "startDate": "2026-08-18", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://careers.shein.com/", "jdRaw": "全球跨境时尚巨头，运营/招商/营销岗位放量巨大"},
    {"company": "大疆创新 DJI", "industry": "智能硬件/全球龙头", "nature": "民企", "batch": "27届校招/实习", "roles": "市场营销、公关传播、海外销售、渠道运营、项目管理", "city": "深圳 / 上海 / 北京", "startDate": "2026-08-15", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://we.dji.com/zh-CN/campus", "jdRaw": "全球无人机霸主，极度欣赏自驱力强、有真实作品集与项目闭环的同学"},
    {"company": "宁德时代 CATL", "industry": "新能源/世界500强", "nature": "民企", "batch": "27届秋招/实习", "roles": "国内外大客户销售、市场战略、项目管理、供应链、人力资源", "city": "宁德 / 上海 / 厦门 / 北京", "startDate": "2026-08-20", "deadline": "2027-02-28", "education": "本科及以上", "url": "https://talent.catl.com/", "jdRaw": "全球动力电池第一，商科销售与职能岗位起薪与成长空间突出"},
    {"company": "美的集团 Midea", "industry": "智能家居/世界500强", "nature": "民企", "batch": "27届美的小将/校招", "roles": "国内营销、海外营销、电商运营、用户运营、财经管理、人力资源", "city": "佛山 / 上海 / 北京 / 深圳 / 全国", "startDate": "2026-08-15", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://careers.midea.com/", "jdRaw": "制造业数字化标杆，营销/电商运营/海外业务放量大、薪资有竞争力"},
    {"company": "海康威视", "industry": "物联科技/优质上市", "nature": "央国企", "batch": "27届秋招/实习", "roles": "国内营销(客户经理)、海外营销、产品运营、市场策划、综合职能", "city": "杭州 / 北京 / 上海 / 全国省会", "startDate": "2026-08-20", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://campushr.hikvision.com/", "jdRaw": "中电科控股龙头，国内/海外营销岗是商科高性价比王牌通道"},
    {"company": "顺丰集团 SF", "industry": "物流科技/世界500强", "nature": "民企", "batch": "27届管培生/校招", "roles": "经营管理储备(管培生)、大客户销售、市场营销、运营管理", "city": "深圳 / 上海 / 北京 / 杭州 / 全国", "startDate": "2026-09-01", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://campus.sf-express.com/", "jdRaw": "直营物流龙头，重视一线经营与大客户开发能力"},
    {"company": "华润集团", "industry": "多元央企/世界500强", "nature": "央国企", "batch": "27届润未来校招", "roles": "华润万象生活运营、华润雪花营销、华润置地商业、综合管培、财务金融", "city": "深圳 / 北京 / 上海 / 杭州 / 全国", "startDate": "2026-09-01", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://runjob.crc.com.cn/", "jdRaw": "市场化程度最高的头部央企，旗下消费/商业/地产商科岗位极多"},
    {"company": "中粮集团 COFCO", "industry": "粮油快消央企/世界500强", "nature": "央国企", "batch": "27届秋招", "roles": "蒙牛/福临门/大悦城市场营销、品牌运营、渠道销售、投资金融、人力行政", "city": "北京 / 上海 / 深圳 / 全国", "startDate": "2026-09-05", "deadline": "2027-01-20", "education": "本科及以上", "url": "https://www.cofco.com/cn/JoinUs/", "jdRaw": "消费类核心央企，兼顾稳定平台与快消营销实战经验"},
    {"company": "招商局集团", "industry": "综合央企/世界500强", "nature": "央国企", "batch": "27届校招", "roles": "招商银行客户经理/管培、招商蛇口商业运营、招商证券、综合管理", "city": "深圳 / 上海 / 北京 / 全国", "startDate": "2026-09-01", "deadline": "2027-01-15", "education": "本科及以上", "url": "https://cmhk.hotjob.cn/", "jdRaw": "顶级商业与金融央企，金融+工商管理双背景极受青睐"},
    {"company": "中国移动", "industry": "通信运营商/世界500强", "nature": "央国企", "batch": "27届秋招/春招", "roles": "市场经营、政企客户经理、产品运营、数据分析、综合职能", "city": "北京 / 上海 / 浙江 / 江苏 / 广东 / 全国", "startDate": "2026-09-01", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://job.10086.cn/", "jdRaw": "全国省分+专业公司放量巨大，政企客户与市场运营岗稳定性强"},
    {"company": "中国工商银行 ICBC", "industry": "国有大行/世界500强", "nature": "央国企", "batch": "27届秋招/寒假实习", "roles": "总行/省分管培生、客户经理(对公/个金)、运营支持、星辰管培生", "city": "北京 / 上海 / 浙江 / 江苏 / 全国", "startDate": "2026-09-01", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://job.icbc.com.cn/", "jdRaw": "宇宙行，工商管理与金融学复合背景完全对口"},
    {"company": "招商银行 CMB", "industry": "股份制银行/世界500强", "nature": "央国企", "batch": "27届校招/寒假实习", "roles": "总行管培生、零售/对公客户经理、市场营销、数字运营", "city": "深圳 / 上海 / 北京 / 杭州 / 南京 / 全国", "startDate": "2026-08-25", "deadline": "2026-12-31", "education": "本科及以上", "url": "https://career.cmbchina.com/", "jdRaw": "零售之王，银行中市场化薪酬与培训体系最好之一"},
    {"company": "迈瑞医疗", "industry": "医疗器械/全球龙头", "nature": "民企", "batch": "27届秋招", "roles": "国内/国际营销管培生、市场推广、商业运营、人力资源", "city": "深圳 / 北京 / 上海 / 全国", "startDate": "2026-08-20", "deadline": "2027-01-31", "education": "本科及以上", "url": "https://campus.mindray.com/", "jdRaw": "国产医疗器械绝对龙头，不限专业招录营销与商业管培生，薪酬顶格"},
]


def get_default_wiki() -> dict:
    return {
        "updatedAt": "",
        "categories": [
            {"id": "interview_qa", "name": "面试高频题库", "desc": "校招/实习通用必考题与结构化高分模板"},
            {"id": "experiences", "name": "面经拆解", "desc": "运营 / 销售BD / 市场 / 快消MT / 央国企真实面经复盘"},
            {"id": "directories", "name": "名企官网名录", "desc": "世界500强外企（含955·WLB）、央国企、优质民企官网直达"},
            {"id": "guides", "name": "校招攻略与工具", "desc": "27届时间轴、网申笔试避坑与自动同步说明"},
        ],
        "interview_qa": [
            {
                "id": "qa_1",
                "title": "请用 1–2 分钟做一下自我介绍",
                "tag": "必考 · 开场破冰",
                "source": "内置校招通识库",
                "summary": "公式：学校专业标签 + 2段最贴合岗位的硬核经历（含结果数字）+ 个人差异化优势（如AI提效/从0到1）+ 强求职动机。",
                "content": (
                    "### 黄金 4 步结构（控制在 60–90 秒）\n"
                    "1. **一句话定位**：你好面试官，我是 XX 大学工商管理与金融学背景的应届生，过去一直围绕「商业增长 / 内容运营 / 客户拓展」做实战。\n"
                    "2. **核心战绩 1（强相关业务）**：在 XXX 项目/实习中，面对什么痛点，我主导了什么动作，最终拿到什么可量化结果（如曝光/转化/营收/留存提升 X%）。\n"
                    "3. **核心战绩 2（能力补全）**：另外在 XXX 经历中，我锻炼了跨团队协同 / 陌生市场开发 / AI工具工作流提效，把原本需要 X 天的产出压缩到 Y 小时。\n"
                    "4. **落回目标岗位**：贵司这个岗位看重 XXX，与我过去一线跑业务、拿结果的习惯高度契合，非常希望能加入团队直接创造价值。\n\n"
                    "**避坑提醒**：不要背简历流水账、不要提无关的兴趣爱好、不要超过 2 分钟。"
                ),
            },
            {
                "id": "qa_2",
                "title": "你最大的优点和缺点分别是什么？",
                "tag": "高频 · 宝洁八大问",
                "source": "内置校招通识库",
                "summary": "优点要绑定岗位核心胜任力并给1个微型案例；缺点必须真实、非岗位致命伤，且已建立可验证的改进机制。",
                "content": (
                    "### 优点回答模板\n"
                    "- **销售/BD岗**：抗压自驱 + 客户需求洞察快（配一个陌生破冰/谈单拿结果的微案例）。\n"
                    "- **运营/市场岗**：结果导向 + 极强网感与 AI 工具提效能力（配一个内容起量或活动转化复盘）。\n\n"
                    "### 缺点回答模板（拒绝假大空「我太追求完美」）\n"
                    "- **安全写法**：初期在推进多线并行任务时，容易把过多精力放在细节打磨上，导致前期节奏偏慢。**改进机制**：后来我强制自己用「MVP先跑通再迭代」原则，给每个环节定 70 分初版截止线，先上线看数据反馈再优化，现在交付速度和质量平衡好了很多。"
                ),
            },
            {
                "id": "qa_3",
                "title": "为什么选择我们公司和这个岗位？（Why Us / Why Role）",
                "tag": "必考 · 动机考察",
                "source": "内置校招通识库",
                "summary": "三层递进：行业趋势判断 → 公司独特护城河/近期业务动作 → 岗位能力与你过往经历的双向匹配。",
                "content": (
                    "### 3 层高分拆解（提前 15 分钟做好功课）\n"
                    "1. **行业层**：点出该赛道的真实变化（如出海增长、本地生活竞争、AI赋能内容营销、新能源/央企数字化转型）。\n"
                    "2. **公司层**：提及 1 个你真实调研过的细节——比如最近发布的新产品、财报增长板块、某个爆款营销战役或高WLB/轮岗培养体系。\n"
                    "3. **个人层**：把 JD 里排名前 2 的要求，直接对应到你简历上的具体项目，证明「我来不是纯从零学起，而是能快速上手」。"
                ),
            },
            {
                "id": "qa_4",
                "title": "讲一件你最有成就感 / 遇到最大挫折的经历（STAR+R 追问防御）",
                "tag": "核心 · 深度挖简历",
                "source": "内置校招通识库",
                "summary": "80%的挂点在于只讲背景不讲困难和动作。结构配比：S(10%) + T(10%) + A(50%，重点讲2个关键决策) + R(15%) + Reflection复盘(15%)。",
                "content": (
                    "### 面试官最常连环追问的 5 个问题\n"
                    "1. 当时为什么选方案 A 而不是方案 B？（考察商业判断力）\n"
                    "2. 这件事里**你个人**具体做了哪一部分，队友做了什么？（挤水分）\n"
                    "3. 数据是怎么统计出来的？对照组/基线是多少？（核查真实性）\n"
                    "4. 如果现在让你重做一次，你会改哪 2 个地方？（考察复盘与成长速度）\n"
                    "5. 团队意见不合或客户拒绝你时，你具体说了什么把局面扭转回来？（考察沟通与抗压）"
                ),
            },
            {
                "id": "qa_5",
                "title": "无领导小组讨论（群面）怎么稳过？（外企 / 管培 / 银行 / 大厂）",
                "tag": "群面 · 实战破局",
                "source": "内置校招通识库",
                "summary": "群面淘汰的不是话少的人，而是「抢话打断、没有框架、全程无推进贡献」的人。拿下「框架搭建者」或「关键推进者」通过率最高。",
                "content": (
                    "### 45 分钟群面拿高分策略\n"
                    "- **读题 5 分钟**：先画 2–3 个核心评估维度（如商业价值/可行性/成本风险），不要只盯着单个选项。\n"
                    "- **前 3 分钟抢框架**：不要急着争 Leader 头衔，直接说「为了帮大家高效收敛，建议我们分 3 步：前 5 分钟定标准、中间 15 分钟逐项打分、最后 5 分钟补漏洞并定 Pre，大家看可以吗？」——瞬间建立隐性领导力。\n"
                    "- **僵局破冰**：当两组吵架时，用「两位分别看重短期转化和长期品牌，我们可以先在 X 维度达成共识，把分歧点折中为分阶段落地」拉回进度。\n"
                    "- **Pre 总结**：即使不是主讲，主动补充 1 条「风险兜底与量化验收指标」极其加分。"
                ),
            },
            {
                "id": "qa_6",
                "title": "销售 / BD 岗位常见压力面：「把这支笔卖给我」/「客户直接挂电话怎么办？」",
                "tag": "销售/BD · 专项必考",
                "source": "内置校招通识库",
                "summary": "核心不是背产品参数，而是「先问需求、挖痛点、给方案、推下一步行动（CTA）」。",
                "content": (
                    "### 压力面标准拆解\n"
                    "1. **卖笔题（SPIN 提问法）**：绝不直接夸笔好写！先反问 2–3 个问题：「您平时签合同多还是做会议记录多？现在用的笔有没有漏墨或不够正式的困扰？」→ 锁定痛点 → 对应卖点 → 促成试用。\n"
                    "2. **被拒绝/挂电话**：先共情降压，区分「现在没空」还是「没需求」；复盘开场前 15 秒是否没戳中对方利益点；换渠道（邮件/微信/转介绍）携带同行案例二次触达，而不是硬杠。"
                ),
            },
            {
                "id": "qa_7",
                "title": "运营 / 市场岗高频业务题：「让你 0 预算把一个账号/活动做起来怎么做？」",
                "tag": "运营/市场 · 业务面",
                "source": "内置校招通识库",
                "summary": "套用「人群分层 → 钩子/选题设计 → 渠道杠杆（UGC/KOC/私域裂变）→ 漏斗数据复盘」四步拆解。",
                "content": (
                    "### 0 预算冷启动 4 步法\n"
                    "1. **精准切口（Target）**：不泛泛而谈「年轻人」，先聚焦最痛的 1 个细分人群和 1 个高频使用场景。\n"
                    "2. **内容杠杆（Hook）**：拆解竞品近 30 天高赞低粉笔记（找可复制的选题结构），用 AI 批量生成脚本初稿 + 人工注入真实情绪与干货，小步快跑测 3 组封面标题。\n"
                    "3. **零成本分发（Growth）**：KOC 置换测评、社群福利钩子裂变、评论区截流与热点借势。\n"
                    "4. **闭环指标（Metrics）**：曝光点击率（CTR）看封面标题、完播/互动率看内容、转化率看钩子，每 3 天淘汰后 50% 方向，加码头部模板。"
                ),
            },
            {
                "id": "qa_8",
                "title": "反问环节问什么最加分？（区分业务面 vs HR面）",
                "tag": "终场 · 高分反问",
                "source": "内置校招通识库",
                "summary": "绝不说「没有问题」！业务面问目标/挑战/前3个月期望；HR面问培养体系与晋升节奏。",
                "content": (
                    "### 直接能用的 4 个高质量反问\n"
                    "- **问业务一面（看重落地）**：如果我有幸加入团队，前 3 个月您最希望新人优先攻克哪一块业务目标？\n"
                    "- **问总监/二面（看重格局）**：接下来半年团队在业务增长上最核心的发力点或瓶颈是什么？\n"
                    "- **问表现优异标准**：您带过的应届生/实习生里，做得最出色的同学通常具备哪 1–2 个共同特质？\n"
                    "- **问 HR 面**：这个岗位的新人培养周期、导师带教机制以及转正/定级考核节奏大概是怎样的？"
                ),
            },
        ],
        "experiences": [
            {
                "id": "exp_1",
                "company": "字节跳动 · 商业化/巨量引擎",
                "role": "销售运营 / 商业化客户经理 (BD)",
                "round": "3轮业务面 + HR面",
                "tag": "销售/BD",
                "source": "校招面经精选",
                "highlights": "极度看重「数据敏感度 + 商业化嗅觉 + 抗压拿结果」，一面深挖简历最硬核的一段拓展经历，二面给真实客户降预算场景做 Case 拆解。",
                "details": (
                    "- **一面（45min）**：自我介绍 → 深挖自营/实习项目的获客成本与复购率 → 怎么判断一个客户值不值得长期投入？→ 如果大客户投放 ROI 下降要求停投，你第一步查什么数据？\n"
                    "- **二面（50min）**：行业理解（短视频/信息流广告 vs 货架电商区别）→ 给你一个陌生区域市场 0 客户冷启动，30 天行动计划怎么排？→ 怎么用 AI 工具提效日常客户诊断？\n"
                    "- **通关要点**：多用漏斗指标（触达→建联→首单→复购/续费）讲话，展示你敢于直面一线业务与目标拆解能力。"
                ),
            },
            {
                "id": "exp_2",
                "company": "小红书 · 社区 / 商业内容运营",
                "role": "内容运营 / 达人运营 / 市场营销",
                "round": "笔试/作品集 + 2轮业务面 + HR",
                "tag": "运营/内容",
                "source": "校招面经精选",
                "highlights": "核心考察「网感 + 社区生态理解 + 爆款复盘能力」。如果你能现场说出小红书近 1 个月的爆款趋势并拆解原因，通过率直接翻倍。",
                "details": (
                    "- **必考问题 1**：你平时刷小红书最关注哪个垂类？最近一条点赞很高但你觉得还能优化的笔记是哪条？\n"
                    "- **必考问题 2**：如果让你运营一个 0 粉新账号，怎么定人设、选题库和前 10 篇发布节奏？\n"
                    "- **必考问题 3**：达人（KOL/KOC）建联转化率低、合作不配合修改脚本怎么处理？\n"
                    "- **通关要点**：提前准备 3–5 页极简「内容/运营拆解作品集 PDF」（可直接用本站画布 PPT 模式制作！）。"
                ),
            },
            {
                "id": "exp_3",
                "company": "宝洁 / 欧莱雅 / 联合利华",
                "role": "快消 500 强管培生 (Brand / CBD / Sales)",
                "round": "网申 + 在线测评 + 群面/AI面 + 2轮单面",
                "tag": "外企500强",
                "source": "校招面经精选",
                "highlights": "核心围绕「宝洁八大问」考察领导力、影响力、创新与数据决策。外企极其看重逻辑结构与真实细节，严禁编造。",
                "details": (
                    "- **测评关**：图形逻辑 + 数字推理 + 情景判断（SJT），提前刷真题熟悉节奏。\n"
                    "- **八大问核心**：① 带领团队突破目标；② 说服反对者采纳你的想法；③ 发现新机会并落地创新；④ 面对突发危机快速决策；⑤ 与不同背景成员高效协作。\n"
                    "- **通关要点**：每个故事提前准备中英文各 1 版，用数据证明前后变化，强调「你是如何影响他人」而不仅是自己埋头干。"
                ),
            },
            {
                "id": "exp_4",
                "company": "美团 / 京东 / 拼多多 / 淘天",
                "role": "商科管培 / 采销 / 商业分析 / 用户运营",
                "round": "行测笔试 + 2–3轮业务面 + HR",
                "tag": "互联网大厂",
                "source": "校招面经精选",
                "highlights": "电商与本地生活巨头极其看重「务实、算账能力、供给与需求双边思维」。",
                "details": (
                    "- **高频业务题**：某品类 GMV 本周环比下降 15%，你怎么拆解定位原因？（公式：`GMV = 流量 × 转化率 × 客单价`，逐层下钻渠道/品类/价格带/供给缺货）。\n"
                    "- **京东采销特色**：非常看重选品嗅觉、供应商谈判技巧、库存周转和毛利意识。\n"
                    "- **通关要点**：回答业务题先给「总公式/拆解框架」，再给出 2–3 个可落地的验证假设，切忌想到哪说到哪。"
                ),
            },
            {
                "id": "exp_5",
                "company": "央国企 / 五大行 / 三大运营商",
                "role": "市场经营 / 客户经理 / 综合管理 / 管培",
                "round": "全国统考笔试 + 无领导/半结构化面试",
                "tag": "央国企",
                "source": "校招面经精选",
                "highlights": "笔试刷题决定入面门槛，面试看重「稳重踏实、表达清晰、长期留存意愿与综合素质」。",
                "details": (
                    "- **笔试构成**：EPI 行测（言语/数量/判断/资料分析）+ 英语 + 行业/金融经济通识 + 性格测试（选积极稳定、团队合作、前后一致）。\n"
                    "- **半结构化必考**：对本单位核心业务的理解？为什么回/来这个城市发展？能否接受基层轮岗？遇到难缠客户如何妥善处理？\n"
                    "- **通关要点**：着装整洁得体，回答条理化（第一、第二、第三），表达清晰的长期稳定发展意愿。"
                ),
            },
        ],
        "directories": [
            # 世界500强 & 955外企
            {"name": "宝洁 P&G", "nature": "外企·500强", "wlb": True, "industry": "快消", "cities": "广州/北京/上海", "roles": "品牌/销售CBD/供应链/CMK", "timeline": "8月-11月秋招，3月春招", "url": "https://www.pgcareers.com/cn/zh"},
            {"name": "联合利华 Unilever", "nature": "外企·500强", "wlb": True, "industry": "快消", "cities": "上海/全国", "roles": "市场/客户发展/HR/供应链", "timeline": "9月-11月秋招", "url": "https://careers.unilever.com/"},
            {"name": "欧莱雅 L'Oréal", "nature": "外企·500强", "wlb": False, "industry": "美妆快消", "cities": "上海/北京/广州", "roles": "市场/电商运营/商业销售", "timeline": "9月-12月，全年日常实习", "url": "https://careers.loreal.com/"},
            {"name": "玛氏 Mars", "nature": "外企", "wlb": True, "industry": "食品快消", "cities": "北京/上海/广州", "roles": "综合管培/销售管培/电商", "timeline": "9月-11月秋招", "url": "https://careers.mars.com/cn/zh"},
            {"name": "雀巢 Nestlé", "nature": "外企·500强", "wlb": True, "industry": "食品快消", "cities": "北京/上海/广州", "roles": "市场/销售/电商/商业分析", "timeline": "9月-12月", "url": "https://www.nestle.com.cn/jobs"},
            {"name": "微软 Microsoft", "nature": "外企·500强", "wlb": True, "industry": "科技", "cities": "北京/上海/苏州", "roles": "客户经理/市场/PM/商务运营", "timeline": "8月-12月，常年实习", "url": "https://careers.microsoft.com/"},
            {"name": "亚马逊 Amazon / AWS", "nature": "外企·500强", "wlb": True, "industry": "科技/跨境电商", "cities": "北京/上海/深圳/成都", "roles": "BD拓展/卖家运营/市场/商分", "timeline": "全年滚动招聘", "url": "https://www.amazon.jobs/zh"},
            {"name": "苹果 Apple", "nature": "外企·500强", "wlb": True, "industry": "消费电子", "cities": "上海/北京/深圳", "roles": "零售渠道/项目管理/运营", "timeline": "全年滚动", "url": "https://www.apple.com/careers/cn/"},
            {"name": "英特尔 Intel", "nature": "外企·500强", "wlb": True, "industry": "半导体", "cities": "上海/北京/成都/大连", "roles": "市场营销/供应链/职能实习", "timeline": "9月-次年3月", "url": "https://jobs.intel.com/"},
            {"name": "英伟达 NVIDIA", "nature": "外企·500强", "wlb": True, "industry": "AI/半导体", "cities": "上海/北京/深圳", "roles": "生态合作/市场/销售运营", "timeline": "8月-12月", "url": "https://www.nvidia.com/en-us/about-nvidia/careers/"},
            {"name": "博世 Bosch", "nature": "外企·500强", "wlb": True, "industry": "工业/汽车", "cities": "上海/苏州/无锡/北京", "roles": "市场/销售/HR/项目实习", "timeline": "全年高频实习 + 9月校招", "url": "https://careers.bosch.cn/"},
            {"name": "西门子 Siemens", "nature": "外企·500强", "wlb": True, "industry": "工业科技", "cities": "北京/上海/苏州/成都", "roles": "商业管培/销售/市场/HR", "timeline": "9月-次年2月", "url": "https://jobs.siemens.com/"},
            {"name": "SAP 思爱普", "nature": "外企", "wlb": True, "industry": "企业软件", "cities": "上海/北京/成都/西安", "roles": "Sales Academy/咨询/运营", "timeline": "9月-次年3月", "url": "https://jobs.sap.com/"},
            {"name": "施耐德电气", "nature": "外企·500强", "wlb": True, "industry": "能源工业", "cities": "北京/上海/深圳/武汉", "roles": "销售管培/市场/商务运营", "timeline": "9月-12月", "url": "https://careers.se.com/"},
            {"name": "霍尼韦尔 Honeywell", "nature": "外企·500强", "wlb": True, "industry": "工业科技", "cities": "上海/北京/武汉/西安", "roles": "商业管培/销售/市场/职能", "timeline": "9月-12月", "url": "https://careers.honeywell.com/"},
            {"name": "强生 J&J", "nature": "外企·500强", "wlb": True, "industry": "医药消费", "cities": "上海/北京/广州", "roles": "商业培训生/电商/财务/HR", "timeline": "9月-11月", "url": "https://careers.jnj.com/"},
            {"name": "阿斯利康 AstraZeneca", "nature": "外企·500强", "wlb": True, "industry": "生物医药", "cities": "上海/北京/广州/杭州", "roles": "商业管培/市场/数字营销", "timeline": "9月-12月", "url": "https://careers.astrazeneca.com/"},
            {"name": "汇丰银行 HSBC", "nature": "外企·500强", "wlb": True, "industry": "外资金融", "cities": "上海/北京/广州/深圳", "roles": "管培生/财富管理/商业银行", "timeline": "8月-11月", "url": "https://www.hsbc.com/careers"},
            {"name": "普华永道 PwC", "nature": "外企·四大", "wlb": False, "industry": "审计咨询", "cities": "北上广深杭宁等", "roles": "审计/税务/咨询/风险", "timeline": "8月-11月秋招，10月寒假实习", "url": "https://www.pwccn.com/zh/careers.html"},
            {"name": "德勤 Deloitte", "nature": "外企·四大", "wlb": False, "industry": "审计咨询", "cities": "北上广深杭汉等", "roles": "审计/咨询/税务/财务顾问", "timeline": "8月-11月秋招", "url": "https://www2.deloitte.com/cn/zh/careers.html"},
            {"name": "宜家 IKEA", "nature": "外企", "wlb": True, "industry": "零售家居", "cities": "上海/北京/广州/成都", "roles": "零售管培/市场/电商运营", "timeline": "9月-12月", "url": "https://www.ikea.cn/cn/zh/this-is-ikea/work-with-us/"},
            {"name": "迪卡侬 Decathlon", "nature": "外企", "wlb": True, "industry": "运动零售", "cities": "上海/北京/深圳/全国", "roles": "商业管培/电商/市场/供应链", "timeline": "全年滚动", "url": "https://recruitment.decathlon.com.cn/"},
            {"name": "耐克 Nike", "nature": "外企·500强", "wlb": True, "industry": "运动品牌", "cities": "上海/北京", "roles": "品牌营销/数字电商/商业规划", "timeline": "9月-12月", "url": "https://jobs.nike.com/"},
            {"name": "PayPal 贝宝", "nature": "外企·500强", "wlb": True, "industry": "金融科技", "cities": "上海", "roles": "商业分析/风控/商家拓展", "timeline": "9月-12月", "url": "https://careers.pypl.com/"},
            # 央国企 & 金融机构
            {"name": "国聘网（央国企官方总站）", "nature": "央国企·官方平台", "wlb": True, "industry": "央国企全行业", "cities": "全国", "roles": "涵盖绝大多数央企/国企官方直投公告", "timeline": "全年每日更新", "url": "https://www.iguopin.com/"},
            {"name": "国家电网", "nature": "央国企·500强", "wlb": True, "industry": "能源电力", "cities": "全国各省市", "roles": "财会/金融/管理/综合（一批+二批）", "timeline": "11月一批，3月二批", "url": "https://zhaopin.sgcc.com.cn/"},
            {"name": "华润集团", "nature": "央国企·500强", "wlb": True, "industry": "消费/地产/多元", "cities": "深圳/北京/上海/全国", "roles": "商业运营/品牌营销/管培/金融", "timeline": "9月-12月，3月春招", "url": "https://runjob.crc.com.cn/"},
            {"name": "中粮集团", "nature": "央国企·500强", "wlb": True, "industry": "粮油快消", "cities": "北京/上海/全国", "roles": "快消营销/大悦城运营/金融", "timeline": "9月-12月", "url": "https://www.cofco.com/cn/JoinUs/"},
            {"name": "招商局集团", "nature": "央国企·500强", "wlb": True, "industry": "金融/商业/交通", "cities": "深圳/上海/北京/全国", "roles": "金融/商业运营/管培/投资", "timeline": "9月-12月", "url": "https://cmhk.hotjob.cn/"},
            {"name": "中国移动 / 电信 / 联通", "nature": "央国企·500强", "wlb": True, "industry": "通信运营商", "cities": "全国各省市", "roles": "市场经营/政企客户经理/产品运营", "timeline": "9月-11月秋招，3月春招", "url": "https://job.10086.cn/"},
            {"name": "五大国有行（工农中建交）", "nature": "央国企·500强", "wlb": True, "industry": "国有银行", "cities": "全国各省市", "roles": "管培生/客户经理/运营/综合", "timeline": "9月-10月秋招，3月春招", "url": "https://job.icbc.com.cn/"},
            {"name": "招商银行", "nature": "央国企·500强", "wlb": False, "industry": "股份制银行", "cities": "深圳/上海/北京/全国", "roles": "总行管培/客户经理/市场运营", "timeline": "8月-11月，寒假实习", "url": "https://career.cmbchina.com/"},
            {"name": "海康威视", "nature": "央国企·上市龙头", "wlb": False, "industry": "物联科技", "cities": "杭州/全国省会", "roles": "国内营销/海外营销/产品运营", "timeline": "8月-12月", "url": "https://campushr.hikvision.com/"},
            {"name": "中兴通讯", "nature": "央国企·通信龙头", "wlb": True, "industry": "通信设备", "cities": "深圳/南京/上海/西安", "roles": "全球营销/客户经理/运营/职能", "timeline": "8月-12月", "url": "https://job.zte.com.cn/"},
            # 优质民企 & 互联网 & 出海独角兽
            {"name": "字节跳动", "nature": "优质民企·互联网", "wlb": False, "industry": "互联网/AI", "cities": "北京/上海/深圳/杭州", "roles": "内容运营/商业化销售BD/市场/产品", "timeline": "8月-11月秋招，全年日常实习", "url": "https://jobs.bytedance.com/campus/"},
            {"name": "小红书", "nature": "优质民企·互联网", "wlb": False, "industry": "社交内容", "cities": "上海/北京", "roles": "社区运营/商业化/市场/策略运营", "timeline": "8月-11月，全年实习", "url": "https://job.xiaohongshu.com/campus"},
            {"name": "腾讯", "nature": "优质民企·500强", "wlb": True, "industry": "互联网/游戏/AI", "cities": "深圳/北京/上海/广州", "roles": "产品/运营/市场/商业分析/HR", "timeline": "8月-11月，全年实习", "url": "https://join.qq.com/"},
            {"name": "阿里巴巴 / 淘天", "nature": "优质民企·500强", "wlb": False, "industry": "电商/云/AI", "cities": "杭州/上海/北京", "roles": "电商运营/行业运营/市场/商分", "timeline": "8月-11月", "url": "https://talent.alibaba.com/campus"},
            {"name": "京东", "nature": "优质民企·500强", "wlb": False, "industry": "零售电商", "cities": "北京/上海/宿迁/全国", "roles": "京东采销/管培(TET)/运营/市场", "timeline": "8月-12月", "url": "https://campus.jd.com/"},
            {"name": "美团", "nature": "优质民企·500强", "wlb": False, "industry": "本地生活", "cities": "北京/上海/成都/全国", "roles": "商业分析/运营/销售BD/管培", "timeline": "8月-11月", "url": "https://campus.meituan.com/"},
            {"name": "安克创新 Anker", "nature": "优质民企·出海", "wlb": False, "industry": "消费电子出海", "cities": "深圳/长沙/北京/上海", "roles": "海外社媒/KOL营销/跨境运营/BD", "timeline": "8月-12月，常年实习", "url": "https://anker-in.jobs.feishu.cn/campus"},
            {"name": "影石创新 Insta360", "nature": "优质民企·出海", "wlb": False, "industry": "智能影像", "cities": "深圳/上海/北京", "roles": "内容营销/社媒运营/海外销售", "timeline": "8月-12月，常年实习", "url": "https://insta360.jobs.feishu.cn/campus"},
            {"name": "大疆创新 DJI", "nature": "优质民企·全球龙头", "wlb": False, "industry": "智能硬件", "cities": "深圳/上海/北京", "roles": "市场营销/公关/海外销售/运营", "timeline": "8月-11月", "url": "https://we.dji.com/zh-CN/campus"},
            {"name": "宁德时代 CATL", "nature": "优质民企·500强", "wlb": False, "industry": "新能源", "cities": "宁德/上海/厦门/北京", "roles": "海内外销售/市场/项目/HR", "timeline": "8月-12月", "url": "https://talent.catl.com/"},
            {"name": "美的集团", "nature": "优质民企·500强", "wlb": True, "industry": "智能家居", "cities": "佛山/上海/北京/全国", "roles": "海内外营销/电商运营/财经/HR", "timeline": "8月-12月", "url": "https://careers.midea.com/"},
            {"name": "迈瑞医疗", "nature": "优质民企·行业龙头", "wlb": True, "industry": "医疗器械", "cities": "深圳/上海/北京/全国", "roles": "海内外营销管培/市场推广/运营", "timeline": "8月-12月", "url": "https://campus.mindray.com/"},
            {"name": "药明康德", "nature": "优质民企·上市龙头", "wlb": True, "industry": "医药研发", "cities": "上海/苏州/无锡/天津", "roles": "商务拓展BD/项目管理/职能", "timeline": "8月-12月", "url": "https://careers.wuxiapptec.com/"},
        ],
        "guides": [
            {
                "id": "g_timeline",
                "title": "2027 届全年校招 & 实习黄金时间轴（商科/运营/销售/管培）",
                "tag": "时间规划",
                "source": "内置校招攻略",
                "content": (
                    "- **2026年 3–5 月（暑期实习黄金期）**：冲刺字节/腾讯/小红书/快消500强暑期实习，拿转正 Return Offer 是最高性价比路径。\n"
                    "- **2026年 6–7 月（秋招提前批）**：大厂/出海独角兽提前批免笔试，优先投递不占正式批名额。\n"
                    "- **2026年 8–10 月（金九银十正式秋招）**：互联网、快消外企 500 强、四大、国有大行、头部央企全面放量，**务必盯紧截止日期，早投早面**。\n"
                    "- **2026年 11–12 月（秋招补录 + 寒假实习）**：大厂/四大/银行/央国企补录与寒假实习集中放出，竞争比主批小。\n"
                    "- **2027年 2–4 月（春招冲刺）**：央国企二批、外企补录、优质民企/出海公司二次放量。"
                ),
            },
            {
                "id": "g_test",
                "title": "网申测评与在线笔试通关清单（北森 / SHL / 智鼎 / 性格测试）",
                "tag": "笔试测评",
                "source": "内置校招攻略",
                "content": (
                    "1. **提前准备计算器 + 草稿纸**：北森/SHL 图表计算题时间极紧（约 45 秒/题），善用估算与排除法。\n"
                    "2. **性格测试（千万别乱选！）**：所有外企/大厂/央企都会测**一致性（测谎题）**，同一含义的题会在不同位置换说法出现 3 次，必须选一致答案；基调保持「目标导向、抗压乐观、乐于协作、遵守规则」。\n"
                    "3. **AI 面试（录屏面）**：光线明亮、直视摄像头、语速平稳，回答严格套用「总结论 + 1/2/3 分点 + 量化结果」，避免长时间停顿。"
                ),
            },
            {
                "id": "g_sync",
                "title": "如何全自动同步你自己的飞书多维表格 & 腾讯文档（15 秒拉完 10,000+ 行）",
                "tag": "系统手册",
                "source": "Resume-Craft 官方指南",
                "content": (
                    "### 为什么第三方「禁止导出/复制」的共享表不能直接爬？\n"
                    "第三方作者关闭了导出与复制权限时，网页端仅渲染只读画布，绕过权限锁既不稳定也违反访问控制边界。\n\n"
                    "### 两种 100% 官方、极速、可每日全自动的同步方案\n"
                    "1. **飞书多维表格官方 OpenAPI（最快，15 秒全量 1 万+行）**：\n"
                    "   - 前往 [飞书开放平台](https://open.feishu.cn) 创建自建应用 → 开通 `bitable:app:readonly` 权限 → 把应用添加到你自己拥有或已存副本的表格协作中。\n"
                    "   - 在本站「同步与记忆」页填入 `App ID`、`App Secret`、`App Token`（`Table ID` 留空即可自动扫描全部子表！）。\n"
                    "   - Python 会自动以每页 500 条高速分页拉取，**招聘表自动进投递大厅，面试题/面经/名录子表自动进本资料库**。\n"
                    "2. **腾讯文档 / Excel 整本 `.xlsx` 拖拽解析（零依赖 1 秒入库）**：\n"
                    "   - 在「同步与记忆」页直接拖入任何导出的 `.xlsx` / `.csv` 文件（或配置腾讯文档官方 OpenAPI Token），系统会一次性解析全部 Sheet，自动识别「开始时间」「截止时间」「内推码」「官网链接」与资料标签页。"
                ),
            },
        ],
    }
