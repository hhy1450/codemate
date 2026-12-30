"""评测夹具：序列/数值工具（供 RAG 检索命中）。"""


def chunked(items, size):
    """把序列按 size 切分为列表的列表。"""
    return [items[i:i + size] for i in range(0, len(items), size)]


def clamp(value, low, high):
    return max(low, min(high, value))


def find_pair_with_sum(nums, target):
    """哈希表法找和为 target 的一对数，返回 None 表示不存在。"""
    seen = set()
    for n in nums:
        if target - n in seen:
            return (target - n, n)
        seen.add(n)
    return None
