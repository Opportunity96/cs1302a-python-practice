def write_bank(add, T):
    D, C, S = "decorator", "combined", "data"

    add("matched", S, "mixed_leaf_paths(root)", "Walk dictionaries and lists", "Mixed containers · lazy DFS",
        """Yield (path, value) for every leaf of root. A dict contributes its keys in insertion order, a list contributes its integer indices in ascending order, and both are branches. All other values, including a tuple, are leaves.
Use depth-first order. An empty container contributes no leaf, and a leaf at the root has path (). Return a generator.""",
        "字典用 .items()，列表用 enumerate()。递归路径统一用元组。", 
        "先判断当前节点是哪种容器。把键和值转换成同一种二元组序列，再对每个子节点用 yield from。遇到叶子时产出一次，不再展开字符串或元组。",
        """
        def mixed_leaf_paths(root):
            def walk(node, path):
                if isinstance(node, dict):
                    children = node.items()
                elif isinstance(node, list):
                    children = enumerate(node)
                else:
                    yield path, node
                    return
                for key, child in children:
                    yield from walk(child, path + (key,))
            yield from walk(root, ())
        """,
        T("Mixed nesting", "list(mixed_leaf_paths({'z': [5, {'x': 6}], 'a': [7]}))", [(("z", 0), 5), (("z", 1, "x"), 6), (("a", 0), 7)]),
        T("A tuple is one leaf", "list(mixed_leaf_paths((2, 4)))", [((), (2, 4))]),
        T("Empty branches", "list(mixed_leaf_paths([{}, [], None]))", [((2,), None)]),
        T("A real generator", "(isgenerator(g), next(g))", (True, ((0,), 3)), "from inspect import isgenerator\ng = mixed_leaf_paths([3, 4])"))

    add("matched", C, "expand_yields(expand)", "Expand each item lazily", "Generator pipelines · yield from",
        """Return a decorator. For each item from the original iterable, call expand(item), then yield all elements from that iterable before requesting the next original item.
The decorated result is a generator. Both sides can be single-use iterators and an expansion can be empty or infinite. Defer calling the original function until the first advance.""",
        "两层迭代中，内层没有结束时，外层不应继续推进。", 
        "用 for 循环逐项访问输入，yield from expand(item) 逐项转发扩展结果。最外层 wrapper 带 yield from，所以调用时不会执行原函数。空扩展会自然跳过。",
        """
        def expand_yields(expand):
            def decorate(f):
                def wrapper(*args, **kwargs):
                    for item in f(*args, **kwargs):
                        yield from expand(item)
                return wrapper
            return decorate
        """,
        T("Empty expansions", "list(expand_yields(range)(lambda: [2, 0, 3])())", [0, 1, 0, 1, 2]),
        T("A lazy, infinite expansion", "(isgenerator(g), list(islice(g, 4)))", (True, [3, 4, 5, 6]), """
        from inspect import isgenerator
        from itertools import count, islice
        g = expand_yields(count)(lambda: [3, 10])()
        """),
        T("Keyword forwarding", "list(expand_yields(iter)(lambda *, words: words)(words=['ab', '', 'c']))", ["a", "b", "c"]),
        T("Source call and pull order", "(log[:], next(g), log)", ([], 1, ["called", 1]), """
        log = []
        def source():
            log.append('called')
            def items():
                for x in [1, 2]:
                    log.append(x)
                    yield x
            return items()
        g = expand_yields(lambda x: [x, x])(source)()
        """))

    add("matched", S, "reachable_in_order(graph, start)", "Visit a graph in breadth-first order", "deque · visited set · adjacency list",
        """Return a list of vertices reachable from start in breadth-first discovery order. Use each adjacency list's order and visit every vertex at most once.
graph maps hashable vertices to lists of neighbors. Missing keys have no outgoing edges. Include start even when it is absent from graph.""",
        "入队时就标记 seen。这样同一顶点被两条边指到时，只入队一次。",
        "队列 popleft 取最早发现的顶点。graph.get(vertex, []) 处理没有出边的顶点。C++ queue 的 front 后 pop 可以用 Python 的 popleft 一步完成。",
        """
        from collections import deque

        def reachable_in_order(graph, start):
            queue = deque([start])
            seen = {start}
            order = []
            while queue:
                vertex = queue.popleft()
                order.append(vertex)
                for neighbor in graph.get(vertex, []):
                    if neighbor not in seen:
                        seen.add(neighbor)
                        queue.append(neighbor)
            return order
        """,
        T("Order and cycle", "reachable_in_order({'s': ['b', 'a'], 'b': ['c'], 'a': ['d', 'c'], 'c': ['s']}, 's')", ["s", "b", "a", "c", "d"]),
        T("Absent start", "reachable_in_order({'a': ['b']}, 'x')", ["x"]),
        T("Repeated edges and self-loops", "reachable_in_order({0: [0, 1, 1, 2], 2: [0]}, 0)", [0, 1, 2]),
        T("Directed edges", "reachable_in_order({0: [1], 2: [0]}, 1)", [1]))

    add("matched", C, "group_runs_by(key)", "Group consecutive items by key", "One-item lookahead · tuple snapshots",
        """Return a decorator. Its generator groups consecutive source items with equal computed keys and yields (group_key, tuple_of_original_items).
Compute the key once per input item. After finding the first item of the next run, emit the previous run immediately. An empty iterable yields nothing. Key values need not be hashable.""",
        "看到不同键时，当前这个元素是下一组的开头。用局部变量留住它。",
        "只有读到下一组首项或源耗尽时，才知道当前组结束。直接对键做相等比较，不用 set。用 tuple(group) 固定交出去的分组，避免后续 append 影响已产出的结果。",
        """
        def group_runs_by(key):
            def decorate(f):
                def wrapper(*args, **kwargs):
                    group = []
                    for item in f(*args, **kwargs):
                        marker = key(item)
                        if group and marker != group_key:
                            yield group_key, tuple(group)
                            group = []
                        if not group:
                            group_key = marker
                        group.append(item)
                    if group:
                        yield group_key, tuple(group)
                return wrapper
            return decorate
        """,
        T("Separated runs with equal keys", "list(group_runs_by(str.lower)(lambda: 'AaBbA')())", [("a", ("A", "a")), ("b", ("B", "b")), ("a", ("A",))]),
        T("Unhashable keys", "list(group_runs_by(lambda x: [x % 2])(lambda: [1, 3, 4])())", [([1], (1, 3)), ([0], (4,))]),
        T("Empty source", "list(group_runs_by(str)(lambda: [])())", []),
        T("Exactly one lookahead and key call per item", "(isgenerator(g), next(g), seen)", (True, (1, (3, 5)), [3, 5, 8]), """
        from inspect import isgenerator
        seen = []
        def key(x):
            seen.append(x)
            return x % 2
        g = group_runs_by(key)(lambda: [3, 5, 8, 10])()
        """))

    add("stretch", D, "keyword_defaults(**defaults)", "Add overrideable keyword defaults", "kwargs unpacking · precedence · stacking",
        """Return a decorator that supplies defaults for named keyword-only parameters of the original function. A caller's explicit keyword takes priority, including an explicit None.
Forward positional arguments and all other keywords unchanged. You may assume supplied default names are accepted as keywords and never conflict with positional arguments. Each invocation must leave defaults unchanged.""",
        "先构造新的字典。先放装饰器默认值，再放调用者的关键字。",
        "字典解包 {**defaults, **kwargs} 让后面的同名键覆盖前面。两个装饰器堆叠时，外层补出的参数是内层收到的 kwargs，所以外层默认值覆盖内层默认值。已有 None 也属于显式提供的值。",
        """
        def keyword_defaults(**defaults):
            def decorate(f):
                def wrapper(*args, **kwargs):
                    combined = {**defaults, **kwargs}
                    return f(*args, **combined)
                return wrapper
            return decorate
        """,
        T("Forward extra named arguments", "f(5, label='now')", (5, 3, "now"), """
        @keyword_defaults(scale=3)
        def f(x, *, scale, label='old'):
            return x, scale, label
        """),
        T("Override and then fall back", "(f(v=None), f())", (None, 9), "f = keyword_defaults(v=9)(lambda *, v: v)"),
        T("Stacked defaults", "(f(), f(x=8))", ((2, 7), (8, 7)), """
        @keyword_defaults(x=2)
        @keyword_defaults(x=1, y=7)
        def f(*, x, y):
            return x, y
        """),
        T("Empty decorator configuration", "keyword_defaults()(lambda *args, **kw: (args, kw))(1, 2, a=3)", ((1, 2), {"a": 3})))

    add("stretch", S, "bracket_error(text)", "Locate the first bracket error", "Stack · indices · sentinel",
        """Ignore non-bracket characters. For each closing bracket from ()[]{}, it must match the most recent unmatched opening bracket.
Return the original string index of the first unexpected or mismatched closing bracket. If no closing bracket is wrong but openings remain, return the earliest unmatched opening index. Return None for balanced input.""",
        "栈里同时保存符号和原字符串下标。结尾没配完时，题目要的是栈底。",
        "遇到左括号入栈。右括号查映射再与栈顶核对。第一次失败立即返回，遍历结束时栈中按时间保存未配对左括号，stack[0] 是最早的。",
        """
        def bracket_error(text):
            starts = "([{"
            matches = {")": "(", "]": "[", "}": "{"}
            stack = []
            for index, char in enumerate(text):
                if char in starts:
                    stack.append((char, index))
                elif char in matches:
                    if not stack or stack[-1][0] != matches[char]:
                        return index
                    stack.pop()
            return stack[0][1] if stack else None
        """,
        T("Nested and balanced", "bracket_error('f([x], {y})')", None),
        T("Mismatched closing", "bracket_error('a([)]')", 3),
        T("Unexpected closing", "bracket_error('x}')", 1),
        T("Earliest unmatched opening", "bracket_error('a(x[{}(')", 1),
        T("Empty and plain text", "(bracket_error(''), bracket_error('abc'))", (None, None)))

    add("stretch", D, "once_per_key(key)", "Cache return values by a supplied key", "Caching · call arguments · metadata",
        """Return a decorator. Compute key(*args, **kwargs) on every call. If this hashable key has been seen by that decorated function, return the exact previously stored object. Otherwise call the function and save the result.
Each function has its own cache, even if the same decorator instance is reused. Preserve __name__ and __doc__. Assume non-recursive calls.""",
        "即使结果是 None，也可能已经缓存。检查键是否在字典里。",
        "key 和 f 接收同一份参数。缓存放在 decorate(f) 内部。用 marker in cache 判断命中，且直接返回已存对象。functools.wraps 可以保留函数名和文档字符串。",
        """
        from functools import wraps

        def once_per_key(key):
            def decorate(f):
                cache = {}
                @wraps(f)
                def wrapper(*args, **kwargs):
                    marker = key(*args, **kwargs)
                    if marker not in cache:
                        cache[marker] = f(*args, **kwargs)
                    return cache[marker]
                return wrapper
            return decorate
        """,
        T("Object identity and collisions", "(f('HI') is f('hi'), f('hi'), log)", (True, ["HI"], ["HI"]), """
        log = []
        @once_per_key(str.lower)
        def f(x):
            log.append(x)
            return [x]
        """),
        T("Cache None and forward keywords", "(f(x=2), f(x=2), log)", (None, None, [2]), """
        log = []
        @once_per_key(lambda *, x: x)
        def f(*, x):
            log.append(x)
        """),
        T("Separate decorated functions", "(one(3), two(3), one(3))", (1, 2, 1), """
        dec = once_per_key(lambda x: x)
        one = dec(lambda x: 1)
        two = dec(lambda x: 2)
        """),
        T("Metadata", "(answer.__name__, answer.__doc__)", ("answer", "An answer."), """
        @once_per_key(lambda: 0)
        def answer():
            "An answer."
            return 1
        """))

    add("stretch", C, "with_last_flag(f)", "Label the last stream item", "Iterator buffering · no extra pulls",
        """Decorate an iterable-producing function. Return a generator yielding (item, is_last) for each source item, with True only for the last one.
Defer source creation until the first advance. Read at most one item ahead and support empty, single-item, and infinite iterables.""",
        "先缓存一项。若又读到一项，缓存值就一定不是最后一项。",
        "用 next(source, missing) 取第一项，并用独立哨兵区分空源。随后每次拿到新的 item，就把旧的 pending 以 False 产出。源结束后把 pending 以 True 产出。",
        """
        def with_last_flag(f):
            def wrapper(*args, **kwargs):
                source = iter(f(*args, **kwargs))
                missing = object()
                pending = next(source, missing)
                if pending is missing:
                    return
                for item in source:
                    yield pending, False
                    pending = item
                yield pending, True
            return wrapper
        """,
        T("Last flag", "list(with_last_flag(lambda: 'abc')())", [("a", False), ("b", False), ("c", True)]),
        T("Empty and singleton None", "(list(with_last_flag(lambda: [])()), list(with_last_flag(lambda: [None])()))", ([], [(None, True)])),
        T("Lookahead boundary", "(isgenerator(g), log[:], next(g), log[:], next(g), log)", (True, [], (0, False), ["call", 0, 1], (1, False), ["call", 0, 1, 2]), """
        from inspect import isgenerator
        log = []
        def f(*, amount):
            log.append('call')
            def stream():
                for i in range(amount):
                    log.append(i)
                    yield i
            return stream()
        g = with_last_flag(f)(amount=5)
        """),
        T("Infinite stream prefix", "list(islice(with_last_flag(count)(), 2))", [(0, False), (1, False)], "from itertools import count, islice"))

    add("stretch", S, "merge_tree(base, updates)", "Merge two nested dictionaries", "Recursive merge · structural independence",
        """Return a new dictionary formed by overlaying updates on base. If a key has dictionary values in both inputs, recursively merge them. Otherwise, an update replaces the base value. Missing keys retain their value.
Create fresh dictionaries for every branch in the result, even if a branch appears in only one input. Do not mutate either input. Non-dictionary leaves are immutable.""",
        "把“复制一个字典分支”看作“用空字典去合并这个分支”。",
        "先遍历 base 保留原分支，然后遍历 updates。两个值都是字典时合并，只有一侧是字典时用空字典模拟深拷贝。只需要复制字典节点，因为题目保证叶子不可变。",
        """
        def merge_tree(base, updates):
            merged = {}
            for key, value in base.items():
                if key not in updates:
                    merged[key] = merge_tree(value, {}) if isinstance(value, dict) else value
            for key, value in updates.items():
                prior = base.get(key)
                if isinstance(value, dict):
                    merged[key] = merge_tree(prior if isinstance(prior, dict) else {}, value)
                else:
                    merged[key] = value
            return merged
        """,
        T("Recursive overlay", "merge_tree({'a': {'x': 1, 'y': 4}, 'b': 3}, {'a': {'x': 8, 'z': 9}})", {"a": {"x": 8, "y": 4, "z": 9}, "b": 3}),
        T("Replacing branch and leaf", "merge_tree({'x': {'a': 1}, 'y': 3}, {'x': 2, 'y': {'b': 4}})", {"x": 2, "y": {"b": 4}}),
        T("Neither input is aliased", "(a, b)", ({"left": {"v": 1}}, {"right": {"deep": {"v": 2}}}), """
        a = {'left': {'v': 1}}
        b = {'right': {'deep': {'v': 2}}}
        out = merge_tree(a, b)
        out['left']['v'] = 8
        out['right']['deep']['v'] = 9
        """),
        T("Empty branch retained", "merge_tree({'x': {}}, {'y': {}})", {"x": {}, "y": {}}))

    add("stretch", D, "return_histogram(key)", "Summarize recursive return values", "Recursion scope · histogram · dual return types",
        """Return a decorator for a function that may call itself through its decorated name. For each outer call, return (original_result, histogram). The histogram counts key(value) for the return value of every call in that tree, including the outer call.
Nested calls return only the original value. Compute one key per return, in return order. Each outer call has its own dictionary. Keys are hashable and calls finish normally.""",
        "用 None 表示当前没有在运行的顶层调用。字典为空只能说明还没收集到结果。",
        "树中的第一个调用负责创建计数字典，后续递归共享它。每层在 f 返回时统计一次。最外层将字典交给用户前把闭包槽位恢复为 None，旧结果不会再被下一轮改写。",
        """
        def return_histogram(key):
            def decorate(f):
                counts = None
                def wrapper(*args, **kwargs):
                    nonlocal counts
                    root = counts is None
                    if root:
                        counts = {}
                    result = f(*args, **kwargs)
                    marker = key(result)
                    counts[marker] = counts.get(marker, 0) + 1
                    if root:
                        histogram = counts
                        counts = None
                        return result, histogram
                    return result
                return wrapper
            return decorate
        """,
        T("Branching call tree", "f(n=3)", (2, {1: 3, 0: 2}), """
        @return_histogram(lambda x: x % 2)
        def f(*, n):
            return n if n < 2 else f(n=n-1) + f(n=n-2)
        """),
        T("Old data survives the next call", "(old, f(0), old)", ((3, {1: 3}), (1, {1: 1}), (3, {1: 3})), """
        @return_histogram(lambda x: 1)
        def f(n):
            return 1 if n == 0 else f(n-1) + 1
        old = f(2)
        """),
        T("Unhashable raw results", "return_histogram(len)(lambda: [1, 2])()", ([1, 2], {2: 1})),
        T("Key called in return order", "(f(2), seen)", ((2, {0: 1, 1: 1, 2: 1}), [0, 1, 2]), """
        seen = []
        def key(x):
            seen.append(x)
            return x
        @return_histogram(key)
        def f(n):
            return 0 if not n else f(n-1) + 1
        """))

    add("stretch", C, "alternate_with(other)", "Alternate two generator sources", "Two iterators · uneven exhaustion",
        """Return a decorator that calls f and other with the same arguments and alternates between their iterable results, beginning with f. When one is exhausted, yield the remainder of the other.
Create each source only on its first turn. Pull only the next item you need to yield, except that discovering exhaustion may require a failed pull. Return a generator.""",
        "用 next(iterator, sentinel) 区分耗尽和普通值。第一项只需要调用 f。",
        "创建左迭代器后先尝试它。第一次需要右边时才创建右迭代器。两边都在时交替，发现一边耗尽就用 yield from 清空另一边。若 f 起初为空，还没有创建右边，可以直接委托。",
        """
        def alternate_with(other):
            def decorate(f):
                def wrapper(*args, **kwargs):
                    left = iter(f(*args, **kwargs))
                    missing = object()
                    first = next(left, missing)
                    if first is missing:
                        yield from other(*args, **kwargs)
                        return
                    yield first
                    right = iter(other(*args, **kwargs))
                    while True:
                        item = next(right, missing)
                        if item is missing:
                            yield from left
                            return
                        yield item
                        item = next(left, missing)
                        if item is missing:
                            yield from right
                            return
                        yield item
                return wrapper
            return decorate
        """,
        T("Uneven lengths", "list(alternate_with(lambda: [10, 20, 30])(lambda: [1, 2])())", [1, 10, 2, 20, 30]),
        T("Either side empty", "(list(alternate_with(lambda: [1])(lambda: [])()), list(alternate_with(lambda: [])(lambda: [2, None, 3])()))", ([1], [2, None, 3])),
        T("Sources created on their own turns", "(isgenerator(g), log[:], next(g), log[:], next(g), log)", (True, [], 4, ["left"], -4, ["left", "right"]), """
        from inspect import isgenerator
        log = []
        def right(*, x):
            log.append('right')
            return [-x]
        @alternate_with(right)
        def left(*, x):
            log.append('left')
            return [x, x+1]
        g = left(x=4)
        """),
        T("Infinite right", "list(islice(alternate_with(count)(lambda: [100])(), 4))", [100, 0, 1, 2], "from itertools import count, islice"))

    add("stretch", S, "count_islands(grid)", "Count four-connected islands", "Grid traversal · seen coordinates",
        """Return the number of islands in a rectangular list of lists containing 0 and 1. Land cells are connected only vertically or horizontally. The grid may have zero rows or zero columns.
Do not mutate grid. Use O(rows * columns) time for a nonempty grid. An iterative traversal is suitable for long islands.""",
        "每次碰到没见过的陆地就加一，然后用栈把整块陆地标记完。",
        "把坐标写成 (row, col) 存到 set。发现新坐标时先标记再入栈，防止重复。外层每个格子扫描一次，内层对土地只扩展四个方向。",
        """
        def count_islands(grid):
            height = len(grid)
            width = len(grid[0]) if grid else 0
            seen = set()
            islands = 0
            for row in range(height):
                for col in range(width):
                    if not grid[row][col] or (row, col) in seen:
                        continue
                    islands += 1
                    pending = [(row, col)]
                    seen.add((row, col))
                    while pending:
                        y, x = pending.pop()
                        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            ny, nx = y + dy, x + dx
                            point = (ny, nx)
                            if 0 <= ny < height and 0 <= nx < width and grid[ny][nx] and point not in seen:
                                seen.add(point)
                                pending.append(point)
            return islands
        """,
        T("Diagonals are separate", "count_islands([[1, 0], [0, 1]])", 2),
        T("Multiple shapes and unchanged input", "(count_islands(grid), grid)", (2, [[1, 0, 0], [1, 1, 0], [0, 0, 1]]), "grid = [[1, 0, 0], [1, 1, 0], [0, 0, 1]]"),
        T("Empty shapes", "(count_islands([]), count_islands([[], []]), count_islands([[0]]))", (0, 0, 0)),
        T("Large connected island", "count_islands([[1] * 2500])", 1))

    add("stretch", C, "count_consumed(f)", "Count values delivered across generators", "Function attributes · shared closure",
        """Decorate an iterable-producing function so that it returns a generator forwarding all source values lazily. Attach a zero-argument method-like function consumed to the wrapper, as in decorated.consumed().
Its result is the total number of values emitted across all generators made by that decorated function. Increment immediately before each yield. Creating, exhausting, or abandoning a generator does not itself increment the count.""",
        "计数要跨生成器共享，迭代器却不能共享。把 count 放进外层闭包。",
        "在包装层里用 nonlocal 把计数加一，然后立刻 yield。把读取函数赋给 wrapper.consumed。这个属性只是函数对象上的普通属性，不需要定义 class。",
        """
        def count_consumed(f):
            count = 0
            def consumed():
                return count
            def wrapper(*args, **kwargs):
                nonlocal count
                for item in f(*args, **kwargs):
                    count += 1
                    yield item
            wrapper.consumed = consumed
            return wrapper
        """,
        T("Interleaved consumption", "(f.consumed(), next(a), f.consumed(), next(b), list(a), f.consumed())", (0, 2, 1, 9, [3], 3), """
        f = count_consumed(lambda *, nums: nums)
        a = f(nums=[2, 3])
        b = f(nums=[9, 8, 7])
        """),
        T("Empty and abandoned generators", "(isgenerator(a), list(f([])), f.consumed())", (True, [], 0), """
        from inspect import isgenerator
        f = count_consumed(lambda items: items)
        a = f([1, 2, 3])
        """),
        T("Independent wrapped functions", "(list(a()), a.consumed(), b.consumed(), list(b()), b.consumed())", ([1, 2], 2, 0, [3], 1), """
        a = count_consumed(lambda: [1, 2])
        b = count_consumed(lambda: [3])
        """),
        T("Original function remains lazy", "(log[:], next(g), log, f.consumed())", ([], 0, ["called"], 1), """
        log = []
        @count_consumed
        def f():
            log.append('called')
            return range(3)
        g = f()
        """))

    add("stretch", S, "top_words(words, k)", "Rank words by frequency", "Counting · tuple sort key",
        """Return up to k (word, frequency) tuples from an iterable of lowercase ASCII words. Sort by descending frequency, breaking ties by ascending lexicographic word order.
If k is zero or negative, return an empty list. The input may be a one-shot iterator.""",
        "排序 key 用二元组，第一项取负，第二项用单词本身。",
        "累计字典后用 sorted(counts.items(), key=...)。Python 按元组顺序比较，-frequency 把最大频率排到前面。直接 reverse=True 会把字典序也反过来。",
        """
        def top_words(words, k):
            if k <= 0:
                return []
            counts = {}
            for word in words:
                counts[word] = counts.get(word, 0) + 1
            return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:k]
        """,
        T("Tie broken alphabetically", "top_words(['z', 'a', 'b', 'z', 'b'], 2)", [("b", 2), ("z", 2)]),
        T("Count outranks lexical order", "top_words(iter(['z', 'a', 'z']), 7)", [("z", 2), ("a", 1)]),
        T("Nonpositive k", "(top_words(['a'], 0), top_words(['a'], -1))", ([], [])),
        T("No words", "top_words([], 2)", []))
