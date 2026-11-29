const civicCategories = [
  { name: '健康医疗', mark: '医', tone: '', summary: '预约挂号、健康咨询与体检' },
  { name: '公共交通', mark: '行', tone: 'teal', summary: '公交换乘及铁路、航空、客运查询' },
  { name: '生活缴费', mark: '缴', tone: 'gold', summary: '水费、电费、燃气费、暖气费及通信缴费' },
  { name: '公共事务', mark: '办', tone: 'purple', summary: '窗口预约、交通违法查询与咨询' },
  { name: '人社公积金', mark: '社', tone: 'teal', summary: '社保业务及公积金办理咨询' },
  { name: '便民查询', mark: '查', tone: 'gold', summary: '天气预报与常用联系电话' }
];

const civicServices = [
  {
    id: 'health',
    name: '社区健康咨询',
    category: '健康医疗',
    description: '预约社区服务点的健康档案、家庭医生签约与随访事项咨询。',
    bookable: true,
    location: '城南社区服务中心 · 健康咨询室',
    hours: '周一至周五 09:00–11:30、14:00–16:30',
    duration: 30,
    weekdays: [1, 2, 3, 4, 5],
    times: ['09:00', '09:30', '10:30', '14:00', '15:30'],
    fields: [
      { name: 'topic', label: '咨询主题', type: 'select', options: ['健康档案', '家庭医生签约', '社区随访安排', '其他健康服务'], required: true },
      { name: 'firstVisit', label: '是否首次到访', type: 'select', options: ['首次到访', '曾到访'], required: true }
    ],
    requirements: ['现场核验时请携带本人有效身份证件或电子健康卡。', '咨询随访安排时，可携带已有的随访记录。'],
    steps: ['选择咨询主题与到访时段', '在个人中心查看确认结果', '按确认时段到咨询室登记']
  },
  {
    id: 'registration',
    name: '门诊预约挂号',
    category: '健康医疗',
    description: '选择社区门诊科室和到诊时段，提交预约挂号申请。',
    bookable: true,
    location: '城南社区卫生服务中心 · 门诊登记台',
    hours: '周一至周六 08:30–11:30、13:30–16:00',
    duration: 20,
    weekdays: [1, 2, 3, 4, 5, 6],
    times: ['08:30', '09:10', '10:30', '13:30', '15:00'],
    fields: [
      { name: 'department', label: '预约科室', type: 'select', options: ['全科门诊', '儿童保健门诊', '口腔门诊'], required: true },
      { name: 'visitType', label: '就诊类型', type: 'select', options: ['初诊', '复诊'], required: true }
    ],
    requirements: ['预约信息须与就诊人一致。代未成年人预约时，由监护人陪同登记。', '现场登记时携带有效身份证件或电子健康卡。'],
    steps: ['选择就诊科室、类型和时段', '查询挂号确认结果', '按确认时段到门诊登记台报到']
  },
  {
    id: 'check',
    name: '居民健康体检咨询',
    category: '健康医疗',
    description: '预约体检登记咨询，了解居民体检的对象、登记材料和现场流程。',
    bookable: true,
    location: '城南社区卫生服务中心 · 体检登记处',
    hours: '周二、周四、周六 08:30–11:00',
    duration: 20,
    weekdays: [2, 4, 6],
    times: ['08:30', '09:10', '10:00', '10:40'],
    fields: [
      { name: 'checkGroup', label: '咨询人群', type: 'select', options: ['普通居民', '老年居民', '青少年'], required: true },
      { name: 'checkTopic', label: '想了解的事项', type: 'select', options: ['登记材料', '体检安排', '报告领取流程'], required: true }
    ],
    requirements: ['现场咨询时携带本人有效身份证件。', '替家人咨询时，请说明体检对象和咨询事项。'],
    steps: ['选择咨询人群和事项', '确认登记咨询时段', '到体检登记处了解后续安排']
  },
  {
    id: 'bus',
    name: '公交出行查询',
    category: '公共交通',
    description: '了解公交线路、实时到站信息与换乘查询方法。',
    bookable: false,
    requirements: ['准备出发站和到达站，或者已知的公交线路名称。'],
    steps: ['在当地公交查询渠道输入站点或线路', '确认上下车方向、换乘站和首末班时间', '出发前查看临时改线和到站信息'],
    guide: [
      { title: '查线路与到站', text: '按线路查询时，先确认上行或下行方向，再找经过的站点及预计到站时间。' },
      { title: '查换乘', text: '按起终站搜索后比较换乘次数与步行距离，并确认末班车能否衔接。' }
    ]
  },
  {
    id: 'rail',
    name: '铁路出行查询',
    category: '公共交通',
    description: '查看车次搜索、乘车站核对与电子客票办理指引。',
    bookable: false,
    requirements: ['查询前确定出发城市、到达城市和乘车日期。'],
    steps: ['按日期和起终站查询车次', '比对车站、发车时间与换乘间隔', '通过铁路官方渠道查询余票并办理购票'],
    guide: [{ title: '核对车站', text: '同一城市可能有多个车站。购票和出发前，应以官方订单所列的完整车站名称为准。' }]
  },
  {
    id: 'flight',
    name: '航空出行查询',
    category: '公共交通',
    description: '了解如何核对航班动态、机场航站楼和行李办理要求。',
    bookable: false,
    requirements: ['查询航班动态时准备航班号或起降城市及日期。'],
    steps: ['在航空公司或机场官方渠道查询航班', '确认航站楼、值机截止时间和行李规定', '前往机场前复核航班状态'],
    guide: [{ title: '代码共享航班', text: '订单可能同时列出销售航班号和实际承运航班号。查询值机柜台时，以实际承运航空公司的说明为准。' }]
  },
  {
    id: 'coach',
    name: '长途客运查询',
    category: '公共交通',
    description: '了解城际大巴班次、上车站点及购票渠道。',
    bookable: false,
    requirements: ['准备出发地、目的地和预计出行日期。'],
    steps: ['通过客运站或当地客运平台查询班次', '核对上车站和中途经停信息', '通过客运站公布的渠道购票并查看检票要求'],
    guide: [{ title: '出发前确认', text: '节假日或恶劣天气期间班次可能调整，请以客运站当日公告为准。' }]
  },
  {
    id: 'water',
    name: '居民水费缴纳指引',
    category: '生活缴费',
    description: '了解供水户号、账单明细和水费缴纳渠道。',
    bookable: false,
    bill: { account: 'DEMO-WATER-001', provider: '演示供水单位', period: '2026 年 11 月', amountFen: 4865, address: '演示小区 1 栋 ** 室' },
    requirements: ['通过本户账单或供水服务渠道核对户号、账单周期及用水地址。'],
    steps: ['从供水账单获取户号', '在本地供水单位公示的渠道查询欠费', '核对账期和金额后在官方渠道缴纳'],
    guide: [{ title: '忘记户号', text: '可从上期账单查找，或通过供水单位公布的客服渠道按地址咨询。体验大厅缴费时，请使用页面提供的示例户号。' }]
  },
  {
    id: 'electric',
    name: '居民电费缴纳指引',
    category: '生活缴费',
    description: '了解电费户号核对、账期查询及线上缴费流程。',
    bookable: false,
    bill: { account: 'DEMO-ELECTRIC-001', provider: '演示供电单位', period: '2026 年 11 月', amountFen: 12246, address: '演示小区 1 栋 ** 室' },
    requirements: ['准备电费户号或本户过往账单。'],
    steps: ['核对用电地址和户号', '查看当期用量、账期与应缴金额', '通过供电单位公示的方式缴纳并查看凭证'],
    guide: [{ title: '账单有疑问', text: '记录账期和争议内容，通过供电单位公布的渠道核对账单。大厅内的电费账单供演示使用。' }]
  },
  {
    id: 'gas',
    name: '居民燃气缴费指引',
    category: '生活缴费',
    description: '了解燃气账单查询、缴费渠道和户号核对方式。',
    bookable: false,
    bill: { account: 'DEMO-GAS-001', provider: '演示燃气单位', period: '2026 年 11 月', amountFen: 7360, address: '演示小区 1 栋 ** 室' },
    requirements: ['准备燃气账户号或账单；充值型燃气表先核对本户的充值方式。'],
    steps: ['核对燃气户号与地址', '查询账单或剩余余额', '按所属燃气公司公布的渠道办理缴费或充值'],
    guide: [{ title: '预付费与后付费', text: '不同表具的充值和账单查询方式可能不同，办理前先查阅本户燃气账户说明。' }]
  },
  {
    id: 'heating',
    name: '居民暖气费缴纳',
    category: '生活缴费',
    description: '了解供暖（采暖、取暖）的户号查询、供暖季账单及缴费方式。',
    bookable: false,
    bill: { account: 'DEMO-HEATING-001', provider: '演示供热单位', period: '2026–2027 供暖季', amountFen: 138000, address: '演示小区 1 栋 ** 室' },
    requirements: ['准备供热账单上的用户编号，核对供暖地址及所属供热单位。'],
    steps: ['从供热账单或供热合同查找用户编号', '核对供暖季、房屋地址和应缴金额', '在供热单位公示的渠道缴费并保存凭证'],
    guide: [{ title: '核对供暖账单', text: '供暖计费方式因地区和房屋情况而异。对账期、计费面积或往期欠费有疑问时，可联系所属供热单位核对。' }]
  },
  {
    id: 'utility-guide',
    name: '电视、手机与一卡通缴费指引',
    category: '生活缴费',
    description: '查找有线电视、手机话费和城市一卡通的缴费及充值渠道。',
    bookable: false,
    requirements: ['按照业务类型准备用户编号、手机号或一卡通卡号。'],
    steps: ['确认运营商或发卡机构', '查询账单或余额并核对账户', '通过官方渠道缴费或充值'],
    guide: [
      { title: '电视与手机', text: '在对应运营商渠道核对账户和账期；办理套餐变更前先查看生效时间。' },
      { title: '城市一卡通', text: '充值方式取决于卡种。使用自助设备或线上充值前，先查看发卡机构公布的适用范围。' }
    ]
  },
  {
    id: 'window',
    name: '综合服务窗口咨询',
    category: '公共事务',
    description: '预约综合窗口咨询社区事务、材料预审与办理进度。',
    bookable: true,
    location: '市民服务中心 · 一层综合服务区',
    hours: '周一至周五 09:00–17:00',
    duration: 20,
    weekdays: [1, 2, 3, 4, 5],
    times: ['09:00', '10:00', '11:00', '14:00', '15:20', '16:20'],
    fields: [
      { name: 'reason', label: '窗口事项', type: 'select', options: ['社区事务咨询', '办理材料预审', '现场进度咨询'], required: true },
      { name: 'reference', label: '既有受理编号', type: 'text', placeholder: '已有业务记录时可填写示例编号', required: false }
    ],
    requirements: ['本人咨询请携带有效身份证件。', '材料预审可携带待核对的资料；已有受理记录时可提供编号。'],
    steps: ['选择窗口事项和到访时段', '查看预约状态与确认后的地址', '携带相应资料到综合服务区']
  },
  {
    id: 'violations',
    name: '交通违法查询指引',
    category: '公共事务',
    description: '了解机动车交通违法记录查询和处理结果核对方式。',
    bookable: false,
    requirements: ['在交管官方渠道实名登录，按提示核验关联的机动车。'],
    steps: ['通过交管官方渠道进入违法查询', '核对违法记录、时间和处理状态', '如需人工核对，可预约交通业务窗口咨询'],
    guide: [{ title: '查询记录', text: '以交管官方渠道显示的记录为准。原型页面不接收真实号牌、证件号码或罚款支付。' }]
  },
  {
    id: 'traffic-window',
    name: '交通业务窗口咨询',
    category: '公共事务',
    description: '预约人工咨询违法记录核对、处理流程和材料准备事项。',
    bookable: true,
    location: '市民服务中心 · 二层交通业务区',
    hours: '周一、周三、周五 09:30–11:30、14:00–16:30',
    duration: 20,
    weekdays: [1, 3, 5],
    times: ['09:30', '10:10', '11:00', '14:00', '15:20'],
    fields: [
      { name: 'matter', label: '咨询事项', type: 'select', options: ['违法记录核对', '处理材料咨询', '业务进度查询'], required: true },
      { name: 'applicant', label: '办理身份', type: 'select', options: ['本人办理', '代为咨询'], required: true }
    ],
    requirements: ['准备本人有效身份证件和相关业务记录。', '代为咨询前请核对窗口公示的授权材料要求。'],
    steps: ['选择咨询事项和办理身份', '提交预约并等待窗口确认', '按确认安排携带材料到交通业务区']
  },
  {
    id: 'social',
    name: '社保业务预约',
    category: '人社公积金',
    description: '预约社保参保登记、权益记录及社保卡业务的窗口咨询。',
    bookable: true,
    location: '市民服务中心 · 三层人社窗口',
    hours: '周一至周五 09:00–12:00、13:30–17:00',
    duration: 30,
    weekdays: [1, 2, 3, 4, 5],
    times: ['09:30', '10:30', '11:00', '13:30', '15:30'],
    fields: [
      { name: 'socialMatter', label: '社保事项', type: 'select', options: ['个人参保登记', '参保权益记录查询', '社保卡申领或补换', '关系转移咨询'], required: true },
      { name: 'applicant', label: '办理对象', type: 'select', options: ['个人', '单位经办人'], required: true }
    ],
    requirements: ['现场核验时请携带有效身份证件。', '单位经办人请提前核对所选事项所需的经办材料。'],
    steps: ['选择社保事项与办理对象', '提交预约并查询预约结果', '按确认时段前往人社窗口']
  },
  {
    id: 'fund',
    name: '公积金业务预约',
    category: '人社公积金',
    description: '预约咨询住房公积金账户查询、提取事项和缴存证明。',
    bookable: true,
    location: '市民服务中心 · 三层公积金窗口',
    hours: '周一至周五 09:00–11:30、14:00–17:00',
    duration: 30,
    weekdays: [1, 2, 3, 4, 5],
    times: ['09:00', '10:00', '11:00', '14:30', '16:00'],
    fields: [
      { name: 'fundMatter', label: '公积金事项', type: 'select', options: ['账户查询', '提取业务咨询', '缴存证明咨询', '异地业务咨询'], required: true },
      { name: 'accountRegion', label: '账户缴存地', type: 'select', options: ['本市缴存', '外地缴存', '尚不确定'], required: true }
    ],
    requirements: ['现场咨询请携带有效身份证件。', '不同业务的材料要求以当地住房公积金管理中心公示为准。'],
    steps: ['确定业务类型和缴存地', '选择公积金窗口预约时段', '查看确认结果并按时前往窗口']
  },
  {
    id: 'weather',
    name: '天气预报查询指引',
    category: '便民查询',
    description: '了解如何查询本地天气、逐小时预报与气象预警。',
    bookable: false,
    requirements: ['准备想查询的城市或区县名称及日期。'],
    steps: ['在气象部门发布渠道选择城市或区县', '查看所需日期的天气和逐小时预报', '出门前核对最新预警及发布时间'],
    guide: [{ title: '查询最新数据', text: '前往当地气象部门或权威天气服务查看实时预报。本原型未接入实时天气。' }]
  },
  {
    id: 'phone',
    name: '常用联系电话指引',
    category: '便民查询',
    description: '按日常生活、便民窗口和公共交通等用途查找官方联系电话。',
    bookable: false,
    requirements: ['先确定联系事项与所属区县。'],
    steps: ['确定要联系的机构或事项', '在其官方网站或服务场所公示中核对号码', '拨打前查看服务时间和受理范围'],
    guide: [
      { title: '政府窗口与社区', text: '在本地政务服务网或街道、社区公示栏查询受理窗口电话。' },
      { title: '公共交通与医疗机构', text: '在公交运营方、客运站或医疗机构的官方页面查找客服及咨询电话。' }
    ]
  }
];

const civicNotices = [
  {
    id: 'hours',
    title: '综合服务窗口受理时间调整',
    date: '2026-11-25',
    category: '服务通知',
    summary: '12 月 1 日起，综合服务 1 号、2 号窗口调整工作日受理时间。',
    body: '示例安排：2026 年 12 月 1 日起，市民服务中心综合服务 1 号和 2 号窗口工作日受理时间由 08:30–16:30 调整为 09:00–17:00。已确认预约以个人中心显示的时段为准。'
  },
  {
    id: 'travel',
    title: '周末公交出行提示',
    date: '2026-11-23',
    category: '出行提示',
    summary: '出发前核对公交方向、换乘站和末班车信息。',
    body: '周末出行前，请通过当地公交运营渠道核对实时到站、运营方向和换乘时间。班次临时调整时，以运营方及站点当日公告为准。'
  },
  {
    id: 'health',
    title: '社区健康咨询与体检预约安排',
    date: '2026-11-21',
    category: '社区资讯',
    summary: '社区健康咨询与体检登记咨询分别开放预约。',
    body: '演示大厅提供社区健康咨询、门诊预约挂号和居民健康体检咨询。选择对应的服务后可查看办理材料、地点和可提交的预约时段。提交后请在个人中心查询确认结果。'
  }
];
