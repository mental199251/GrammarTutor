def check_anbn_language():

    s = input("请输入一个只由 a 和 b 组成的字符串: ").strip()

    if not s:
        print("字符串为空")
        return

    # 统计个数
    count_a = s.count('a')
    count_b = s.count('b')

    # 构造理想的合法字符串进行比对
    expected_pattern = 'a' * count_a + 'b' * count_b

    # 综合逻辑判断
    is_valid_pattern = (s == expected_pattern) # 保证a在前，b在后
    is_balanced = (count_a == count_b)         # 保证 n = m
    is_not_empty = (count_a >= 1)              # 保证 n >= 1

    if is_valid_pattern and is_balanced and is_not_empty:
        print(f"'{s}' 属于该语言")
    else:
        print(f"'{s}' 不属于该语言")

if __name__ == "__main__":
    check_anbn_language()