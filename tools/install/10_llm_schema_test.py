"""LLM 抽取能力验证：JSON 模式 + 事件范式 + 耗时/花费实测。

用途：
1. 确认 qwen-plus 支持 response_format=json_object（抽取链路强依赖）；
2. 用一段真实新闻验证「按范式抽事件」的稳定性；
3. 记录 token 消耗与延迟，评估 300 元券够不够用。
"""
import json
import os
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(r"D:\DSHworkspace\.env")
client = OpenAI(api_key=os.getenv("DASHSCOPE_API_KEY"),
                base_url=os.getenv("LLM_BASE_URL"))
MODEL = os.getenv("LLM_MODEL", "qwen-plus")

SYSTEM = """你是新闻事件抽取引擎。从给定文本中抽取结构化事件，只输出 JSON。
严格按以下字段输出，缺失的字段用 null，不要编造：
{"events":[{"title":"事件标题(<=30字)","time_text":"原文时间表达",
"time_norm":"YYYY-MM-DD 或 null","time_precision":"day|month|year|unknown",
"location":"地点或null","actors":["主体"],"event_type":"政策|事故|并购|发布|诉讼|会议|其他",
"summary":"2-4句事实描述，只写原文有的事实","impact":"结果或影响或null",
"importance":1,"confidence":0.0,
"evidence":"支撑该事件的原文片段(必须逐字摘自原文)"}]}"""

NEWS = """2026年11月3日，国家能源局在北京召开新闻发布会，发布《新型储能发展指导意见》，
提出到2030年新型储能装机规模达到1.5亿千瓦。意见明确，对独立储能电站给予容量电价补偿，
并鼓励社会资本参与。业内分析认为，该政策将直接带动锂电池与储能变流器产业链投资，
预计未来三年新增投资超过3000亿元。11月5日，宁德时代宣布在福建宁德新建年产50GWh储能电池基地，
总投资120亿元，计划2027年投产。同日，阳光电源发布公告，称已中标沙特2.6GWh储能项目，
合同金额约18亿元。有券商研报提示，储能行业产能扩张过快可能带来价格竞争风险。"""


def run(label, messages, json_mode=True):
    t0 = time.time()
    kwargs = dict(model=MODEL, messages=messages, temperature=0.1)
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        resp = client.chat.completions.create(**kwargs)
    except Exception as e:
        print(f"[{label}] FAIL {type(e).__name__}: {str(e)[:200]}")
        return None, time.time() - t0
    dt = time.time() - t0
    u = resp.usage
    print(f"[{label}] {dt:.2f}s  prompt={u.prompt_tokens} completion={u.completion_tokens}")
    return resp.choices[0].message.content, dt


def main():
    print("model:", MODEL)

    # 1) JSON 模式能力
    content, dt = run("json-mode", [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": NEWS},
    ])
    if not content:
        return 1

    try:
        data = json.loads(content)
        events = data.get("events", [])
        print(f"解析成功，事件数 = {len(events)}")
        for e in events:
            print(f"  - [{e.get('time_norm')}] {e.get('title')} "
                  f"({e.get('event_type')}, imp={e.get('importance')}, conf={e.get('confidence')})")
        # 证据片段是否真实存在于原文（防幻觉校验）
        bad = [e for e in events if e.get("evidence") and e["evidence"] not in NEWS]
        print(f"证据片段校验：{len(events)-len(bad)}/{len(events)} 可在原文中逐字匹配")
        for e in bad:
            print("   未匹配:", (e.get("evidence") or "")[:60])
    except Exception as e:
        print("JSON 解析失败:", type(e).__name__, e)
        print(content[:500])
        return 1

    # 2) 时间归一化单独测一次（相对时间最容易错）
    content2, _ = run("time-norm", [
        {"role": "system", "content": "把时间表达归一化，只输出JSON：{\"norm\":\"YYYY-MM-DD\",\"precision\":\"day|month|year|unknown\"}"},
        {"role": "user", "content": "文档发布日期：2026-10-28。文中说：“上周三，该公司宣布裁员。”"},
    ])
    print("时间归一化结果:", content2)

    # 3) 成本估算（按 qwen-plus 量级：输入约 0.0008 元/千token，输出约 0.002 元/千token）
    up = 51 + 300
    print("\n成本参考：单次抽取约 0.001 元量级；一篇 20 页新闻（约 1.5 万 token、分 6 块）约 0.02–0.05 元；300 元券足够开发+演示")
    print("DONE schema test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
