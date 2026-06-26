import re

def grammar_analyzer():
    # 输入原始文法
    grammar_text = """
    S -> AB
    A -> aA | a
    B -> bB | b
    """
    
    print(f"文法:\n{grammar_text.strip()}")

    # 自动解析符号
    non_terminals = set()
    all_symbols = set()
    
    # 预处理
    lines = [line.strip() for line in grammar_text.strip().split('\n') if line.strip()]
    
    for line in lines:
        if "->" in line:
            left, right = line.split("->")
            # 左部一定是名义上的非终结符
            left_symbols = set(re.findall(r'\w', left))
            non_terminals.update(left_symbols)
            
            # 提取右部的所有字母数字符号
            right_symbols = set(re.findall(r'\w', right))
            all_symbols.update(left_symbols)
            all_symbols.update(right_symbols)

    # 终结符 = 所有符号 - 非终结符
    terminals = all_symbols - non_terminals

    # 交互识别
    while True:
        user_input = input("\n请输入一个字符 (输入 q 退出): ").strip()
        if user_input.lower() == 'q':
            break
            
        if len(user_input) != 1:
            print("请仅输入单个字符。")
            continue

        if user_input in non_terminals:
            print(f"'{user_input}' 是非终结符")
        elif user_input in terminals:
            print(f"'{user_input}' 是终结符")
        else:
            print(f"'{user_input}' 不属于本文法符号。")

if __name__ == "__main__":
    grammar_analyzer()