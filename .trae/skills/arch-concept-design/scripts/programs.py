"""项目类型、功能角色与房间名称词库：让图纸与文案适配不同建筑类型。"""
from __future__ import annotations

TYPE_LABELS = {
    "cultural_creative": "文化创意综合体",
    "culture": "文化建筑",
    "office": "办公研发建筑",
    "commercial": "商业建筑",
    "residential": "居住社区",
    "education": "教育建筑",
    "mixed": "综合建筑",
}

PROFILES: dict[str, dict] = {
    "creative": {
        "label": "文化创意 / 复合社区",
        "default_coverage": 0.38,
        "default_green": 0.32,
        "default_parking_ratio": 0.8,
        "role_labels": {
            "main": "创意办公",
            "culture": "展览空间",
            "commercial": "文创商业",
            "shared": "共享服务",
            "workshop": "创意工坊",
            "public": "公共客厅",
        },
        "rooms": {
            "main": ["开放办公", "设计工作室", "会议室", "洽谈室", "共享工位", "茶水打印"],
            "culture": ["主展厅", "主题展廊", "公共教育", "藏品库", "文创商店"],
            "commercial": ["文创零售", "咖啡轻餐", "主题店铺", "后勤储藏"],
            "shared": ["共享大厅", "路演厅", "共享会议", "休息区", "服务台"],
            "workshop": ["创客工坊", "手作教室", "材料库", "设备间"],
            "public": ["门厅", "接待", "公共服务", "休息等候", "咖啡吧"],
        },
        "default_program": [
            ("创意办公", "main", 0.40),
            ("文化展览", "culture", 0.20),
            ("文创商业", "commercial", 0.16),
            ("共享服务", "shared", 0.14),
            ("创意工坊", "workshop", 0.10),
        ],
        "keywords": ["院落", "滨水", "公共客厅", "共享", "文化", "创意"],
    },
    "office": {
        "label": "办公 / 研发园区",
        "default_coverage": 0.36,
        "default_green": 0.32,
        "default_parking_ratio": 0.8,
        "role_labels": {
            "main": "研发办公",
            "culture": "展示会议",
            "commercial": "园区商业",
            "shared": "共享服务",
            "workshop": "实验工坊",
            "public": "园区客厅",
        },
        "rooms": {
            "main": ["开放办公", "独立办公室", "会议室", "洽谈室", "茶水间", "打印区"],
            "culture": ["展示中心", "发布厅", "会议中心", "贵宾接待"],
            "commercial": ["员工餐厅", "咖啡", "便利商业", "后勤"],
            "shared": ["共享大厅", "路演厅", "共享会议", "休息区"],
            "workshop": ["实验室", "打样间", "材料库", "设备间"],
            "public": ["门厅", "前台接待", "访客等候", "展厅"],
        },
        "default_program": [
            ("研发办公", "main", 0.58),
            ("展示会议", "culture", 0.12),
            ("园区商业", "commercial", 0.14),
            ("共享服务", "shared", 0.16),
        ],
        "keywords": ["效率", "标准层", "园区", "共享", "研发"],
    },
    "commercial": {
        "label": "商业 / 街区",
        "default_coverage": 0.42,
        "default_green": 0.25,
        "default_parking_ratio": 0.8,
        "role_labels": {
            "main": "零售主力",
            "culture": "体验活动",
            "commercial": "精品商业",
            "shared": "公共服务",
            "workshop": "手作体验",
            "public": "公共中庭",
        },
        "rooms": {
            "main": ["零售主力店", "品牌店铺", "餐饮", "收银", "后勤"],
            "culture": ["中庭活动", "艺术展廊", "儿童体验", "会员中心"],
            "commercial": ["精品零售", "咖啡轻餐", "主题餐饮", "快闪店"],
            "shared": ["服务大厅", "休息区", "卫生间", "母婴室"],
            "workshop": ["手作体验", "工作室", "仓储"],
            "public": ["主中庭", "服务台", "活动发布", "休息区"],
        },
        "default_program": [
            ("零售主力", "main", 0.42),
            ("餐饮体验", "commercial", 0.24),
            ("文化体验", "culture", 0.12),
            ("公共服务", "shared", 0.12),
            ("手作工坊", "workshop", 0.10),
        ],
        "keywords": ["街区", "商业", "人气", "首层", "运营"],
    },
    "residential": {
        "label": "居住 / 人才社区",
        "default_coverage": 0.30,
        "default_green": 0.35,
        "default_parking_ratio": 1.0,
        "role_labels": {
            "main": "住宅单元",
            "culture": "社区文化",
            "commercial": "社区商业",
            "shared": "共享配套",
            "workshop": "创客空间",
            "public": "社区大堂",
        },
        "rooms": {
            "main": ["起居室", "卧室", "厨房餐厅", "卫生间", "阳台"],
            "culture": ["社区文化站", "阅览室", "活动室"],
            "commercial": ["社区商业", "便利店", "餐饮", "快递服务"],
            "shared": ["共享客厅", "共享办公", "健身房", "儿童活动"],
            "workshop": ["创客空间", "手工坊", "储藏"],
            "public": ["入户大堂", "管家服务", "访客等候", "快递区"],
        },
        "default_program": [
            ("住宅", "main", 0.72),
            ("社区商业", "commercial", 0.09),
            ("社区文化", "culture", 0.06),
            ("共享配套", "shared", 0.10),
            ("创客空间", "workshop", 0.03),
        ],
        "keywords": ["日照", "通风", "邻里", "社区", "全龄"],
    },
    "education": {
        "label": "教育 / 校园",
        "default_coverage": 0.32,
        "default_green": 0.35,
        "default_parking_ratio": 0.35,
        "role_labels": {
            "main": "教学单元",
            "culture": "图书报告",
            "commercial": "生活服务",
            "shared": "共享学习",
            "workshop": "实验工坊",
            "public": "校园客厅",
        },
        "rooms": {
            "main": ["普通教室", "灵活教室", "教师办公", "研讨室"],
            "culture": ["图书阅览", "报告厅", "校史展廊", "自习区"],
            "commercial": ["学生餐厅", "咖啡", "生活超市"],
            "shared": ["共享大厅", "社团活动", "会议", "休息区"],
            "workshop": ["实验室", "创客工坊", "准备室", "器材库"],
            "public": ["门厅", "接待", "家长等候", "展示区"],
        },
        "default_program": [
            ("教学单元", "main", 0.52),
            ("图书报告", "culture", 0.16),
            ("生活服务", "commercial", 0.12),
            ("共享学习", "shared", 0.12),
            ("实验工坊", "workshop", 0.08),
        ],
        "keywords": ["安全", "活力", "共享", "日照", "接送"],
    },
    "culture": {
        "label": "文化 / 博览建筑",
        "default_coverage": 0.36,
        "default_green": 0.35,
        "default_parking_ratio": 0.5,
        "role_labels": {
            "main": "研究办公",
            "culture": "展览空间",
            "commercial": "文创商业",
            "shared": "公共服务",
            "workshop": "艺术工坊",
            "public": "文化大厅",
        },
        "rooms": {
            "main": ["常设展厅", "专题展厅", "研究办公", "藏品库"],
            "culture": ["主展厅", "临展厅", "公共教育", "报告厅"],
            "commercial": ["文创商店", "咖啡轻餐", "书店", "后勤"],
            "shared": ["共享大厅", "导览服务", "休息区", "志愿者之家"],
            "workshop": ["艺术工坊", "修复室", "材料库", "装卸间"],
            "public": ["门厅", "票务接待", "寄存", "休息等候"],
        },
        "default_program": [
            ("展览空间", "culture", 0.40),
            ("研究办公", "main", 0.20),
            ("文创商业", "commercial", 0.13),
            ("公共服务", "shared", 0.15),
            ("艺术工坊", "workshop", 0.12),
        ],
        "keywords": ["展览", "公共性", "叙事", "人流", "大空间"],
    },
}

TYPE_TO_PROFILE = {
    "cultural_creative": "creative",
    "culture": "culture",
    "office": "office",
    "commercial": "commercial",
    "residential": "residential",
    "education": "education",
    "mixed": "creative",
}


def resolve_profile(type_key: str) -> dict:
    key = TYPE_TO_PROFILE.get(type_key, "creative")
    data = dict(PROFILES[key])
    data["key"] = key
    return data


def role_labels(profile_key: str) -> dict[str, str]:
    return PROFILES.get(profile_key, PROFILES["creative"])["role_labels"]


def role_rooms(profile_key: str, role: str) -> list[str]:
    prof = PROFILES.get(profile_key, PROFILES["creative"])
    return prof["rooms"].get(role, prof["rooms"]["main"])


def type_label(type_key: str) -> str:
    return TYPE_LABELS.get(type_key, "综合建筑")
