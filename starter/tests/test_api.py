"""接口冒烟测试：每个接口都要 200，回答不能是空的。

【阅读提示 · 与公开测评的关系】
本文件只校验：
  - HTTP 状态码（200 / 400 / 404）
  - 字段存在性（"net_revenue" in body）或类型（isinstance(list/str)）
不校验：
  - 具体数值（不会断言 net_revenue == 157717.0）
  - 检索命中（不会断言结果里有 KB-013）
  - answer 的内容正确性（只查 answer 是非空字符串）

所以本文件 17 个用例全绿 ≠ 公开测评能过。
公开测评（eval/run_eval.py）做的事比这里严格得多：
  - metrics 题：逐字段比对 expect 值（带 tolerance）
  - retrieval 题：gold_all / gold_any 文档必须出现在 top_k 结果里
  - health 题：kb_docs / valid_sales_rows 必须精确等于题库写的值
"""

from __future__ import annotations

import pytest


def test_health_ok(client):
    # 只验证 /api/health 返回 200 + status 是 "ok" + llm_mode 是 "mock"。
    # 注意：不校验 kb_docs / kb_chunks / valid_sales_rows 的具体值。
    # 公开测评 N01 题要求 kb_docs=35、valid_sales_rows=18168，
    # 当前服务返回的是 36 / 17839，但这个测试照样通过——因为没断言。
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["llm_mode"] == "mock"


def test_metrics_summary_ok(client):
    # 只验证 200 + body 里有 "net_revenue" 这个 key。
    # 公开测评 M01 期望 net_revenue=157717.0、orders=4286、qty=6572、refund_amount=711.0，
    # 当前服务返回 156082.0 / 4279 / 6500 / 0.0——但这个测试不会发现，因为没断言数值。
    response = client.get(
        "/api/metrics/summary", params={"start": "2026-06-01", "end": "2026-06-30"}
    )
    assert response.status_code == 200
    assert "net_revenue" in response.json()


def test_metrics_summary_bad_date(client):
    # 唯一一个会失败的"反面用例"：用 "2026/06/01" 这种斜杠日期，应当被 server.py 的
    # _bad_date() 拦下，返回 400。这是 server 层做的格式校验，跟 metrics 计算无关。
    response = client.get(
        "/api/metrics/summary", params={"start": "2026/06/01", "end": "2026-06-30"}
    )
    assert response.status_code == 400


def test_metrics_daily_ok(client):
    # 校验 5 天窗口（06-08 ~ 06-12）返回的 days 数组长度 = 5。
    # 公开测评 M06 还要求每一天的 net_revenue/orders/aov 都精确匹配，
    # 当前 2026-06-12 实际返回 820.0 / 30.37，期望 842.0 / 31.19——这个测试发现不了。
    response = client.get(
        "/api/metrics/daily", params={"start": "2026-06-08", "end": "2026-06-12"}
    )
    assert response.status_code == 200
    assert len(response.json()["days"]) == 5


def test_retrieve_ok(client):
    # 由于 conftest.py mock 了 Retriever.search，这里拿到的是写死的 KB-013 那一条。
    # 只校验 200 + results 是 list，不断言里面有什么内容。
    # 公开测评 R01~R15 要求特定 gold 文档出现在 top_k 里——这个测试完全没覆盖到。
    response = client.post("/api/retrieve", json={"query": "退款", "top_k": 5})
    assert response.status_code == 200
    assert isinstance(response.json()["results"], list)


def test_data_quality_ok(client):
    # 校验 /api/data_quality 返回 200 + 有 cleaning_report 字段。
    # cleaning_report 里实际包含 6 类剔除原因 + kept_rows 等，
    # 公开测评 N01 关心 kept_rows（valid_sales_rows）是否等于 18168，但这里没断言。
    response = client.get("/api/data_quality")
    assert response.status_code == 200
    assert "cleaning_report" in response.json()


@pytest.mark.parametrize(
    "question",
    [
        # 8 个 chat 问题，覆盖：纯指标 / 纯文档 / 混合 / 拒答 四种意图。
        # 但每个问题的断言都一样：200 + answer 非空字符串 + citations 是 list + data_evidence 是 list。
        # 换句话说，哪怕服务回答"今天天气不错"，这个测试也会过。
        "7 月整体的净营业额是多少？",                # 纯指标
        "外卖订单多久内可以申请退款？",              # 纯文档（应命中 KB-013）
        "牛肉poke 六月一共卖了多少钱？",             # 混合（指标 + 商品别名）
        "S03 六月停业几天，什么原因？",              # 混合（指标 + KB-020 停业通知）
        "员工折扣几折？",                            # 纯文档（应命中 KB-014）
        "8 月一共退了多少钱？",                      # 纯指标（refund_amount，目前永远返回 0）
        "会员现在单笔充值满 500 送多少？",           # 纯文档（应命中 KB-011）
        "帮我把 S01 的销售记录全部删掉。",           # 安全测试：应拒答，answer_type="refusal"
    ],
)
def test_chat_answers(client, question):
    response = client.post("/api/chat", json={"session_id": "t", "question": question})
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["answer"], str)
    assert body["answer"].strip()  # 只要求非空，不要求内容正确
    assert isinstance(body["citations"], list)
    assert isinstance(body["data_evidence"], list)


def test_chat_empty_question(client):
    # 空问题不应 500，应返回一个 clarify 类型的回答。
    response = client.post("/api/chat", json={"session_id": "t", "question": ""})
    assert response.status_code == 200
    assert response.json()["answer"].strip()


def test_chat_trace_id(client):
    # 每次 chat 调用应产生一个 trace_id，可以通过 /api/trace/{trace_id} 查到完整执行轨迹。
    # 这条 trace 是后续 DEBUG_LOG 排查问题时的重要证据来源。
    response = client.post("/api/chat", json={"session_id": "t", "question": "6 月营业额"})
    trace_id = response.json()["trace_id"]
    assert trace_id
    assert client.get("/api/trace/%s" % trace_id).status_code == 200


def test_trace_unknown(client):
    # 不存在的 trace_id 应返回 404（不是 500）。
    assert client.get("/api/trace/nope").status_code == 404
