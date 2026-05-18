import re

# =========================
# 基础节点
# =========================
from nodes.get_tenant_token import get_token
from nodes.create_bitable import create_bitable
from nodes.set_permission import set_permission
from nodes.get_table_id import get_table_id
from nodes.get_fields import get_fields
from nodes.put_fields import put_fields
from nodes.delete_field import delete_field
from nodes.post_field import post_field

# =========================
# 记录节点
# =========================
from nodes.post_records import post_records
from nodes.batch_create_records import batch_create_records
from nodes.batch_delete_records import batch_delete_records

# =========================
# 初始化 state
# =========================
state = {}

state["field_ids"] = []

# =========================
# 用户输入表格名称
# =========================
table_name = input("请输入要创建的多维表格名称：").strip()

state["table_name"] = table_name

# =========================
# 用户输入字段
# =========================
field_input = input("请输入要新增的字段名称（多个字段用逗号分隔）：")

state["new_fields"] = [
    f.strip()
    for f in re.split(r"[，,]", field_input)
    if f.strip()
]

if not state["new_fields"]:
    print("未输入有效字段名")
    exit()

# =========================
# 1️⃣ 获取 token
# =========================
state = get_token(state)

# =========================
# 2️⃣ 创建多维表格
# =========================
state = create_bitable(state)

# =========================
# 3️⃣ 设置权限
# =========================
if state.get("app_token"):
    state = set_permission(state)

# =========================
# 4️⃣ 获取 table_id
# =========================
state = get_table_id(state)

# =========================
# 5️⃣ 获取字段
# =========================
state = get_fields(state)

# =========================
# 6️⃣ 修改索引字段
# =========================
if state.get("field0_id") or state.get("field_ids"):

    state = put_fields(
        state,
        field_name="序号（索引字段）",
        field_index=0
    )

# =========================
# 7️⃣ 删除默认字段
# =========================
while state.get("field_ids"):

    state = delete_field(
        state,
        field_index=0
    )

# =========================
# 8️⃣ 批量新增字段
# =========================
for name in state.get("new_fields", []):

    if name and name.strip():

        state = post_field(
            state,
            field_name=name.strip()
        )

# =====================================================
# ================= AI 操作层 ==========================
# =====================================================

while True:

    print("\n==============================")
    print("你想对记录执行什么操作？")
    print("1 查询记录")
    print("2 新增记录")
    print("3 删除记录")
    print("0 退出")
    print("==============================")

    user_action = input("请输入操作编号：").strip()

    # =========================
    # 查询记录
    # =========================
    if user_action == "1":

        print("\n开始查询记录...")

        # AI filter 预留接口
        state["filter"] = None

        state = post_records(state)

        records = state.get("records", [])

        print(f"\n共查询到 {len(records)} 条记录")

        for item in records:

            print(item)

    # =========================
    # 新增记录
    # =========================
    elif user_action == "2":

        print("\n开始新增记录...")

        # AI生成 records 预留接口
        # 后面 AI 可以自动生成 records_to_create

        user_name = input("请输入姓名：").strip()

        user_score = input("请输入分数：").strip()

        state["records_to_create"] = [
            {
                "姓名": user_name,
                "分数": user_score
            }
        ]

        state = batch_create_records(state)

    # =========================
    # 删除记录
    # =========================
    elif user_action == "3":

        print("\n开始删除记录...")

        # 先查询
        state = post_records(state)

        # 自动提取 record_id
        state["record_ids"] = [
            item["record_id"]
            for item in state.get("records", [])
        ]

        if not state["record_ids"]:

            print("没有可删除记录")

        else:

            print(f"即将删除 {len(state['record_ids'])} 条记录")

            confirm = input("确认删除？(y/n): ").strip().lower()

            if confirm == "y":

                state = batch_delete_records(state)

    # =========================
    # 退出
    # =========================
    elif user_action == "0":

        print("程序结束")

        break

    else:

        print("无效输入，请重新输入")

# =========================
# 最终输出
# =========================
print("\n工作流执行完成")

print("表格名称:", state.get("table_name"))

print("table_id:", state.get("table_id"))

print("表格链接:", state.get("app_url"))