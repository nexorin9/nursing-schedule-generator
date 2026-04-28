"""模拟数据生成器 - 生成患者、医嘱、护士等模拟数据."""

import random
from datetime import time, timedelta, datetime
from typing import List, Dict
from dataclasses import dataclass

from .models import (
    LongTermOrder, Nurse, NursingStation, ExecutionSlot, ORDER_INTERVAL_TYPES
)
from .shift_schedule import ShiftSchedule


# 中文姓名库
FIRST_NAMES = [
    "王", "李", "张", "刘", "陈", "杨", "赵", "黄", "周", "吴",
    "徐", "孙", "胡", "朱", "高", "林", "何", "郭", "马", "罗",
    "梁", "宋", "郑", "谢", "韩", "唐", "冯", "于", "董", "萧",
]

LAST_NAMES = [
    "明", "丽", "芳", "敏", "静", "桂", "英", "华", "慧", "巧",
    "娜", "玲", "，强", "磊", "军", "洋", "勇", "艳", "芬", "花",
    "婷", "凯", "辉", "健", "瑞", "芳", "霞", "萍", "红", "梅",
]

# 常用药品名称库
DRUG_NAMES = [
    ("头孢克肟", "g"),
    ("阿莫西林", "g"),
    ("左氧氟沙星", "ml"),
    ("奥美拉唑", "mg"),
    ("泮托拉唑", "mg"),
    ("头孢曲松", "g"),
    ("头孢哌酮", "g"),
    ("氨溴索", "ml"),
    ("溴己新", "ml"),
    ("氨茶碱", "ml"),
    ("地塞米松", "mg"),
    ("甲泼尼龙", "mg"),
    ("氯化钾", "ml"),
    ("葡萄糖酸钙", "ml"),
    ("硫酸镁", "ml"),
    ("胰岛素", "u"),
    ("低分子肝素", "支"),
    ("前列地尔", "ml"),
    ("丹参酮", "ml"),
    ("血塞通", "ml"),
]

# 药品剂量范围
DOSAGE_RANGES = {
    "头孢克肟": (0.1, 0.2),
    "阿莫西林": (0.25, 0.5),
    "左氧氟沙星": (5, 10),
    "奥美拉唑": (20, 40),
    "泮托拉唑": (40, 80),
    "头孢曲松": (1, 2),
    "头孢哌酮": (1, 2),
    "氨溴索": (15, 30),
    "溴己新": (4, 8),
    "氨茶碱": (5, 10),
    "地塞米松": (5, 10),
    "甲泼尼龙": (40, 80),
    "氯化钾": (10, 15),
    "葡萄糖酸钙": (10, 20),
    "硫酸镁": (10, 20),
    "胰岛素": (4, 20),
    "低分子肝素": (0.4, 0.6),
    "前列地尔": (10, 20),
    "丹参酮": (10, 20),
    "血塞通": (10, 20),
}

# 用药途径
ROUTES = ["口服", "静脉注射", "肌肉注射", "皮下注射", "雾化吸入", "静脉滴注"]


@dataclass
class Patient:
    """患者数据类（模拟用）"""
    id: str
    name: str
    age: int
    gender: str
    station_id: str
    bed_number: int


def generate_patients(n: int, station_id: str = "S001") -> List[Patient]:
    """生成 N 个模拟患者

    Args:
        n: 患者数量
        station_id: 病区ID

    Returns:
        患者列表
    """
    patients = []
    for i in range(n):
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)
        name = first + last
        age = random.randint(18, 85)
        gender = random.choice(["男", "女"])

        patient = Patient(
            id=f"P{i+1:03d}",
            name=name,
            age=age,
            gender=gender,
            station_id=station_id,
            bed_number=1 + i
        )
        patients.append(patient)

    return patients


def generate_orders_for_patient(
    patient: Patient,
    days: int = 30,
    base_date: datetime = None
) -> List[LongTermOrder]:
    """为单个患者生成长期医嘱

    Args:
        patient: 患者对象
        days: 模拟天数
        base_date: 基准日期

    Returns:
        医嘱列表
    """
    if base_date is None:
        base_date = datetime.now()

    orders = []
    # 每个患者 5-10 条医嘱
    num_orders = random.randint(5, 10)

    # 随机选择医嘱类型组合
    interval_types = list(ORDER_INTERVAL_TYPES.keys())

    for i in range(num_orders):
        # 随机选择间隔类型
        interval_type = random.choice(interval_types)
        interval_hours = ORDER_INTERVAL_TYPES[interval_type]

        # 随机选择药品
        drug_name, default_unit = random.choice(DRUG_NAMES)

        # 获取该药品的剂量范围
        dosage_range = DOSAGE_RANGES.get(drug_name, (1, 10))
        dosage = round(random.uniform(*dosage_range), 2)

        # 计算首选时间窗（基于间隔类型）
        # Q4H: 6-10, 14-18, 22-2
        # Q6H: 6-10, 14-18, 22-2
        # Q8H: 8-10, 16-18, 24-2
        # Q12H: 8-10, 20-22
        # BID: 8-10, 20-22
        # TID: 8-10, 14-16, 20-22
        # QD: 8-10

        if interval_type == "Q4H":
            # 每天6次：0,4,8,12,16,20
            first_time = random.choice([(0, 4), (4, 8), (8, 12), (12, 16), (16, 20), (20, 24)])
            window_start = time((first_time[0] % 24), 0)
            window_end = time((first_time[1] % 24), 0)
        elif interval_type == "Q6H":
            # 每天4次：0,6,12,18
            times = [(0, 6), (6, 12), (12, 18), (18, 24)]
            selected = random.choice(times)
            window_start = time((selected[0] % 24), 0)
            window_end = time(selected[1] % 24, 0)
        elif interval_type == "Q8H":
            times = [(0, 8), (8, 16), (16, 24)]
            selected = random.choice(times)
            window_start = time((selected[0] % 24), 0)
            window_end = time(selected[1] % 24, 0)
        elif interval_type == "Q12H":
            times = [(0, 12), (12, 24)]
            selected = random.choice(times)
            window_start = time((selected[0] % 24), 0)
            window_end = time(selected[1] % 24, 0)
        elif interval_type == "BID":
            # 每天2次：8,20
            if random.random() < 0.5:
                window_start = time(8, 0)
                window_end = time(10, 0)
            else:
                window_start = time(20, 0)
                window_end = time(22, 0)
        elif interval_type == "TID":
            # 每天3次
            times = [(8, 10), (14, 16), (20, 22)]
            selected = random.choice(times)
            window_start = time((selected[0] % 24), 0)
            window_end = time(selected[1] % 24, 0)
        else:  # QD
            window_start = time(8, 0)
            window_end = time(10, 0)

        route = random.choice(ROUTES)

        order = LongTermOrder(
            id=f"O{patient.id[1:]}{i+1:02d}",
            patient_id=patient.id,
            patient_name=patient.name,
            drug_name=drug_name,
            dosage=str(dosage),
            unit=default_unit,
            interval_hours=interval_hours,
            preferred_window_start=window_start,
            preferred_window_end=window_end,
            route=route
        )
        orders.append(order)

    return orders


def generate_orders(patients: List[Patient], days: int = 30) -> List[LongTermOrder]:
    """为所有患者生成医嘱

    Args:
        patients: 患者列表
        days: 模拟天数

    Returns:
        所有医嘱列表
    """
    all_orders = []
    for patient in patients:
        orders = generate_orders_for_patient(patient, days)
        all_orders.extend(orders)

    return all_orders


def generate_nurses(stations: List[NursingStation], nurses_per_station: int = 6) -> List[Nurse]:
    """为病区生成护士

    Args:
        stations: 病区列表
        nurses_per_station: 每个病区的护士数量

    Returns:
        护士列表
    """
    nurses = []
    shift_types = ["day", "evening", "night"]

    for station in stations:
        for i in range(nurses_per_station):
            first = random.choice(FIRST_NAMES)
            last = random.choice(LAST_NAMES)
            name = first + last

            # 轮转分配班次
            shift_type = shift_types[i % len(shift_types)]

            nurse = Nurse(
                id=f"N{station.id[1:]}{i+1:02d}",
                name=name,
                station_id=station.id,
                shift_type=shift_type
            )
            nurses.append(nurse)

    return nurses


def generate_stations(n: int = 1) -> List[NursingStation]:
    """生成病区

    Args:
        n: 病区数量

    Returns:
        病区列表
    """
    station_names = [
        "内科一病区", "内科二病区", "外科一病区", "外科二病区",
        "儿科病区", "妇产科病区", "ICU病区", "心内科病区",
        "神经内科病区", "呼吸内科病区"
    ]

    stations = []
    for i in range(n):
        name = station_names[i % len(station_names)]
        station = NursingStation(
            id=f"S{i+1:03d}",
            name=name,
            bed_count=random.randint(20, 40)
        )
        stations.append(station)

    return stations


def generate_execution_slots(
    orders: List[LongTermOrder],
    nurses: List[Nurse],
    days: int = 30,
    deviation_minutes: int = 30
) -> List[ExecutionSlot]:
    """为医嘱生成执行时间槽（带随机偏差模拟真实场景）

    Args:
        orders: 医嘱列表
        nurses: 护士列表
        days: 模拟天数
        deviation_minutes: 随机偏差范围（分钟）

    Returns:
        执行时间槽列表
    """
    slots = []
    base_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    for order in orders:
        # 计算该医嘱在给定天数内的执行次数
        executions_per_day = int(24 / order.interval_hours)
        total_executions = executions_per_day * days

        for i in range(total_executions):
            # 计算执行时间
            exec_hour = int(i * order.interval_hours)
            exec_time = time(exec_hour % 24, random.randint(0, 59))

            # 添加随机偏差
            deviation = random.randint(-deviation_minutes, deviation_minutes)
            total_minutes = exec_hour * 60 + deviation
            if total_minutes < 0:
                total_minutes += 24 * 60
            elif total_minutes >= 24 * 60:
                total_minutes -= 24 * 60

            adjusted_hour = total_minutes // 60
            adjusted_minute = total_minutes % 60
            adjusted_time = time(adjusted_hour % 24, adjusted_minute)

            # 分配护士（轮转）
            nurse = nurses[i % len(nurses)]

            slot = ExecutionSlot(
                order_id=order.id,
                nurse_id=nurse.id,
                patient_id=order.patient_id,
                execution_time=adjusted_time,
                duration_minutes=random.randint(10, 20)
            )
            slots.append(slot)

    return slots


class Simulator:
    """模拟数据生成器类"""

    def __init__(
        self,
        n_patients: int = 100,
        n_stations: int = 1,
        nurses_per_station: int = 6,
        days: int = 30
    ):
        """初始化模拟器

        Args:
            n_patients: 患者数量
            n_stations: 病区数量
            nurses_per_station: 每个病区护士数
            days: 模拟天数
        """
        self.n_patients = n_patients
        self.n_stations = n_stations
        self.nurses_per_station = nurses_per_station
        self.days = days

        self.stations: List[NursingStation] = []
        self.nurses: List[Nurse] = []
        self.patients: List[Patient] = []
        self.orders: List[LongTermOrder] = []
        self.slots: List[ExecutionSlot] = []

    def generate_all(self) -> "Simulator":
        """生成所有模拟数据"""
        # 生成病区
        self.stations = generate_stations(self.n_stations)

        # 生成护士
        self.nurses = generate_nurses(self.stations, self.nurses_per_station)

        # 为每个病区分配护士
        for station in self.stations:
            station_nurses = [n for n in self.nurses if n.station_id == station.id]
            station.nurses.extend(station_nurses)

        # 生成患者
        self.patients = generate_patients(self.n_patients, self.stations[0].id if self.stations else "S001")

        # 生成医嘱
        self.orders = generate_orders(self.patients, self.days)

        # 生成执行时间槽
        self.slots = generate_execution_slots(self.orders, self.nurses, self.days)

        return self

    def get_stats(self) -> Dict:
        """获取模拟数据统计"""
        return {
            "n_stations": len(self.stations),
            "n_nurses": len(self.nurses),
            "n_patients": len(self.patients),
            "n_orders": len(self.orders),
            "n_slots": len(self.slots),
            "order_types": self._count_order_types(),
        }

    def _count_order_types(self) -> Dict[str, int]:
        """统计医嘱类型分布"""
        counts = {}
        for order in self.orders:
            key = f"Q{int(order.interval_hours)}H" if order.interval_hours < 24 else "QD/BID/TID"
            # 更精确的分类
            if order.interval_hours == 4:
                key = "Q4H"
            elif order.interval_hours == 6:
                key = "Q6H"
            elif order.interval_hours == 8:
                key = "Q8H"
            elif order.interval_hours == 12:
                key = "Q12H"
            elif order.interval_hours == 24:
                key = "QD"
            else:
                key = f"Q{int(order.interval_hours)}H"

            counts[key] = counts.get(key, 0) + 1

        return counts


def create_sample_data(n_patients: int = 100) -> Simulator:
    """创建示例数据（便捷函数）"""
    sim = Simulator(n_patients=n_patients)
    sim.generate_all()
    return sim