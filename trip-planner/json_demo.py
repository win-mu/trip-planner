import json

# 模拟LLM返回的响应
response = """
这是为你生成的旅行计划：

```json
{
  "city": "北京",
  "start_date": "2026-03-27",
  "travel_days": 3,
  "preferences": ["历史文化", "美食"]
}
```

希望你旅途愉快！
"""

print("原始响应：")
print(response)
print("=" * 50)

# 模拟代码中的查找逻辑
if "```json" in response:
    json_start = response.find("```json") + 7
    json_end = response.find("```", json_start)
    json_str = response[json_start:json_end].strip()
    print(f"找到 ```json 标记")
    print(f"提取的JSON字符串：")
    print(json_str)
    print("=" * 50)
    
    # 解析JSON
    data = json.loads(json_str)
    print("解析后的字典：")
    print(data)
    print("=" * 50)
    
    # 打印具体值
    print(f"城市：{data['city']}")
    print(f"天数：{data['travel_days']}")
    print(f"偏好：{data['preferences']}")

