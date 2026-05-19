export const GENERATION_MODES = [
  {
    key: 'ai_generate_default',
    title: '我没有参考图',
    subtitle: '上传服装图，AI 帮我生成高清参考图',
    description: '用户只上传一件衣服，不提供风格参考图。系统自动使用默认电商展示提示词，生成标准电商模特图。',
    fromIcon: '👕',
    toIcon: '✨',
    available: true,
  },
  {
    key: 'image_to_image_reference',
    title: '我有参考图',
    subtitle: '上传参考图，直接转换服装风格',
    description: '用户上传服装图，同时可以上传参考图，系统基于参考图进行风格迁移和模特替换。',
    fromIcon: '👔',
    toIcon: '🖼️',
    available: true,
  },
  {
    key: 'smart_redesign',
    title: '智能改款',
    subtitle: '保留服装基因，生成改款方案',
    description: '用户上传服装图片并描述修改方向，AI 在保留核心特征的基础上生成改款方案。',
    fromIcon: '🧥',
    toIcon: '✂️',
    available: true,
  },
  {
    key: 'model_video',
    title: '模特视频',
    subtitle: '模特图生成短视频',
    description: '上传服装图或模特图，生成模特展示短视频。当前阶段为功能预告。',
    fromIcon: '🎬',
    toIcon: '▶️',
    available: false,
    badge: '即将支持',
  },
];

export const STYLE_TAGS = [
  '电商主图', '白底商品图', '韩系通勤', '欧美街拍', '轻奢棚拍',
  '杂志大片', '小红书种草', '夏日户外', '直播间商品图', '简约高级',
];

export const SHOOT_PLANS = [
  '高级拍摄方案', '素人感', '棚拍', '街拍', '详情页', '主图',
];

export const PLATFORMS = [
  '淘宝', '唯品会', '小红书', '抖音', '拼多多', '独立站',
];

export const DEFAULT_USER_PROMPT = (
  '请根据用户上传的服装图片，自动生成一张标准电商服装展示图。' +
  '要求保持衣服原有款式、颜色、图案、纹理、材质和版型不变，' +
  '生成真实模特上身效果。模特姿态自然，服装穿着合理，背景简洁干净，' +
  '光线明亮柔和，构图突出服装主体，整体画面清晰、高级、真实，' +
  '适合作为电商主图、商品展示图或详情页首图使用。'
);

export const DEFAULT_NEGATIVE_PROMPT = (
  '服装款式改变，颜色失真，图案错误，纹理丢失，衣服变形，版型不一致，' +
  '模特身体比例异常，手指畸形，脸部扭曲，姿势不自然，背景杂乱，画面模糊，' +
  '低清晰度，过度美颜，过度艺术化，不符合电商展示，商品主体不突出，' +
  '衣服细节缺失，生成多件不同衣服，错误文字，水印，logo，乱码，边缘破损，穿帮，衣服与身体不贴合。'
);

export const MOCK_RESULT_URL = 'data:image/svg+xml,' + encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="800" viewBox="0 0 600 800">
    <defs><linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" style="stop-color:#5b4cc4"/><stop offset="100%" style="stop-color:#a78bfa"/></linearGradient></defs>
    <rect width="600" height="800" fill="#f5f3ff"/>
    <circle cx="300" cy="320" r="120" fill="url(#g)" opacity="0.15"/>
    <text x="300" y="340" text-anchor="middle" font-size="64">✨</text>
    <text x="300" y="420" text-anchor="middle" font-size="26" fill="#5b4cc4" font-family="sans-serif" font-weight="bold">AI 生成结果</text>
    <text x="300" y="455" text-anchor="middle" font-size="14" fill="#a0a0a0" font-family="sans-serif">电商模特展示图</text>
    <rect x="100" y="500" width="400" height="2" rx="1" fill="#e0dcf7"/>
    <text x="300" y="540" text-anchor="middle" font-size="12" fill="#c0c0c0" font-family="sans-serif">1200 × 1600 · JPEG · 92%</text>
    <text x="300" y="565" text-anchor="middle" font-size="12" fill="#c0c0c0" font-family="sans-serif">风格: 电商主图 · 平台: 淘宝、小红书</text>
  </svg>`
);
