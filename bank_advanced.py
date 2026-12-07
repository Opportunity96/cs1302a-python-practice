def write_bank(add, T):
    D, C, S = "decorator", "combined", "data"

    add("stretch", S, "rebuild_tree(entries)", "Rebuild a dictionary from tuple paths", "Incremental tree construction · shared prefixes",
        """Each entry is (path, value), where path is a nonempty tuple of hashable keys. Return a nested dictionary whose leaves are the given values. The paths are distinct and no leaf path is a prefix of another.
Entries can arrive in any order and be a one-shot iterable. Preserve each leaf value as given. A value is never a dictionary.""",
        "每次从根重新出发。沿路径建到倒数第二层，最后一个键直接存值。",
        "path[:-1] 是要经过的目录，path[-1] 是最终的叶子键。用 setdefault 在共享前缀处接着写旧分支。元组键是完整的单个键，直接使用它。",
        """
        def rebuild_tree(entries):
            tree = {}
            for path, value in entries:
                branch = tree
                for key in path[:-1]:
                    branch = branch.setdefault(key, {})
                branch[path[-1]] = value
            return tree
        """,
        T("Shared and unrelated prefixes", "rebuild_tree([( ('a','x'), 1), (('z',), 4), (('a','y'), 9)])", {"a": {"x": 1, "y": 9}, "z": 4}),
        T("Empty entries", "rebuild_tree(iter([]))", {}),
        T("Integer and tuple keys", "rebuild_tree(iter([((3, ('x','y')), [1]), ((3, 5), None)]))", {3: {("x", "y"): [1], 5: None}}),
        T("Preserve leaf identity", "rebuild_tree([( ('a','b'), value)])['a']['b'] is value", True, "value = [1]"))

    add("stretch", C, "append_return(f)", "Append a generator's final return value", "yield from · generator return value",
        """Decorate a generator function. Forward each original yielded value unchanged and then emit one final pair ('return', value), where value is the value of the original generator's return statement. An implicit return gives None.
Return a generator, start it lazily, and forward all arguments. If the consumer stops before source exhaustion, the final pair has not yet been emitted.""",
        "yield from 可以写在赋值语句的右边。转发完以后，它的值是什么？",
        "yield from f(...) 会把原生成器产出的值逐项交出去。原生成器 return 时，yield from 表达式的结果就是那个返回值。普通 for 循环会丢掉这个信息。",
        """
        def append_return(f):
            def wrapper(*args, **kwargs):
                result = yield from f(*args, **kwargs)
                yield "return", result
            return wrapper
        """,
        T("Explicit return", "list(f(n=3))", [0, 1, 2, ("return", 3)], """
        @append_return
        def f(*, n):
            yield from range(n)
            return n
        """),
        T("Implicit return", "list(append_return(lambda: (x for x in [5]))())", [5, ("return", None)]),
        T("No original items", "list(f())", [("return", 9)], """
        @append_return
        def f():
            yield from ()
            return 9
        """),
        T("Lazy execution", "(isgenerator(g), seen[:], next(g), seen[:], next(g), seen)", (True, [], 5, ["start"], ("return", 6), ["start", "finish"]), """
        from inspect import isgenerator
        seen = []
        @append_return
        def f():
            seen.append('start')
            yield 5
            seen.append('finish')
            return 6
        g = f()
        """))

    add("advanced", D, "memoize_recursive(key)", "Measure recursive memoization", "Recursive cache · hit/miss counts",
        """Return a decorator for normally returning functions that may recurse through their decorated name. Memoize results using key(*args, **kwargs). Every call, including a recursive call, is a hit if its key is already cached and a miss otherwise.
Save a result after the original call completes. Attach wrapper.stats(), a zero-argument callable returning (hits, misses). Each decorated function has its own cache and counters. No call recursively requests a key still being computed.""",
        "计数点放在调用原函数之前，缓存写入放在返回之后。",
        "命中时直接从字典返回，递归调用这时不会再展开。未命中先加 misses，再计算并写入缓存。测试里 f(5) 展开到 f(0) 后，右侧重复子问题会命中，所以能通过 stats 检查递归是否真的经过装饰器。",
        """
        def memoize_recursive(key):
            def decorate(f):
                cache = {}
                hits = misses = 0
                def stats():
                    return hits, misses
                def wrapper(*args, **kwargs):
                    nonlocal hits, misses
                    marker = key(*args, **kwargs)
                    if marker in cache:
                        hits += 1
                        return cache[marker]
                    misses += 1
                    result = f(*args, **kwargs)
                    cache[marker] = result
                    return result
                wrapper.stats = stats
                return wrapper
            return decorate
        """,
        T("Recursive hits", "(f(5), f.stats(), f(5), f.stats())", (5, (3, 6), 5, (4, 6)), """
        @memoize_recursive(lambda n: n)
        def f(n):
            return n if n < 2 else f(n-1) + f(n-2)
        """),
        T("Keywords and None", "(f(x=0), f(x=0), f.stats())", (None, None, (1, 1)), "f = memoize_recursive(lambda *, x: x)(lambda *, x: None)"),
        T("Independent counters", "(a(1), a(1), b(1), a.stats(), b.stats())", (1, 1, 2, (1, 1), (0, 1)), """
        dec = memoize_recursive(lambda x: x)
        a = dec(lambda x: 1)
        b = dec(lambda x: 2)
        """),
        T("Cached identity", "(f.stats(), f(2) is f(2), f.stats())", ((0, 0), True, (1, 1)), "f = memoize_recursive(lambda x: x)(lambda x: [x])"))

    add("advanced", S, "shortest_route(graph, start, end)", "Reconstruct a shortest route", "BFS · parent dictionary",
        """Return one shortest path as a list from start to end in an unweighted directed graph. If several shortest paths exist, return the one found first by breadth-first search visiting neighbors in the given list order.
Return None if end is unreachable. Missing dictionary entries have no outgoing edges. If start == end, return [start]. Vertices are hashable and may include None.""",
        "父节点字典可以顺便当 seen。恢复路径时沿父节点走到 start，再把列表倒过来。",
        "第一次把某点加入队列时，保存它从哪来到。BFS 保证这条边属于最短路。恢复时检查是否已经走到 start，因为 None 也可以是合法顶点。",
        """
        from collections import deque

        def shortest_route(graph, start, end):
            previous = {start: None}
            pending = deque([start])
            while pending and end not in previous:
                node = pending.popleft()
                for neighbor in graph.get(node, []):
                    if neighbor not in previous:
                        previous[neighbor] = node
                        pending.append(neighbor)
            if end not in previous:
                return None
            path = [end]
            while path[-1] != start:
                path.append(previous[path[-1]])
            path.reverse()
            return path
        """,
        T("Tie follows neighbor order", "shortest_route({'s': ['b','a'], 'b': ['t'], 'a': ['t']}, 's', 't')", ["s", "b", "t"]),
        T("Shorter path wins", "shortest_route({0: [1,2], 1: [3], 3: [5], 2: [5]}, 0, 5)", [0, 2, 5]),
        T("None is a vertex", "shortest_route({'s': [None], None: ['t']}, 's', 't')", ["s", None, "t"]),
        T("Cycles and absent vertices", "(shortest_route({1: [2], 2: [1]}, 1, 3), shortest_route({}, 5, 5))", (None, [5])))

    add("advanced", C, "keyed_totals(key)", "Maintain separate running totals", "Scoped dictionaries · generator composition",
        """Return a decorator for functions producing iterables of (item, amount) pairs, where amount is an integer. Yield (item, total) for each pair, where total is the sum of amounts seen so far in this generator for key(item).
Keys are hashable. Totals start at zero per generator. Call key once per item and never prefetch an input pair. A returned generator can be passed directly to another decorator-produced generator.""",
        "字典放进 wrapper，键只用于找累计值。输出仍然保留原来的 item。",
        "每条流内部负责读一项、算一个键、更新一个桶，然后产出原 item 和新总量。两个这样的装饰器堆叠时，外层拿到的是内层当前的累计值，因此累加的是内层实际产出的 amount。",
        """
        def keyed_totals(key):
            def decorate(f):
                def wrapper(*args, **kwargs):
                    totals = {}
                    for item, amount in f(*args, **kwargs):
                        marker = key(item)
                        totals[marker] = totals.get(marker, 0) + amount
                        yield item, totals[marker]
                return wrapper
            return decorate
        """,
        T("Independent totals and negative values", "list(keyed_totals(str.lower)(lambda: [('A', 3), ('b', 1), ('a', -5)])())", [("A", 3), ("b", 1), ("a", -2)]),
        T("Two interleaved streams", "(next(a), next(b), next(a), next(b))", (("x", 1), ("x", 10), ("x", 3), ("x", 14)), """
        f = keyed_totals(str)(lambda *, amounts: (('x', n) for n in amounts))
        a = f(amounts=[1, 2])
        b = f(amounts=[10, 4])
        """),
        T("Stacked decorators", "list(f())", [("a", 2), ("b", 5), ("a", 11)], """
        @keyed_totals(lambda item: 0)
        @keyed_totals(str)
        def f():
            yield from [('a', 2), ('b', 3), ('a', 4)]
        """),
        T("One key evaluation per emitted pair", "(isgenerator(g), seen[:], next(g), seen)", (True, [], ("a", 1), ["a"]), """
        from inspect import isgenerator
        seen = []
        def key(item):
            seen.append(item)
            return len(item)
        g = keyed_totals(key)(lambda: [('a', 1), ('b', 2)])()
        """))

    add("advanced", C, "windowed(size, step=1)", "Emit overlapping or spaced windows", "Lazy windows · exact consumption",
        """Return a decorator whose generator yields complete windows as tuples at starts 0, step, 2 * step, and so on. Each window has size consecutive items.
Assume size and step are positive. Skip incomplete final windows. Do not read beyond the end of a window before emitting it, including for single-use or infinite inputs.""",
        "下一次窗口可能复用一部分数据，也可能要先跳过几项。分别算保留长度和跳过长度。",
        "用 islice 先取第一窗。发生重叠时保留 window[step:]，再补到 size。间隔大于窗口长度时，从同一个迭代器先跳过 gap，再读下一窗。每次只读到窗口右边界。",
        """
        from itertools import islice

        def windowed(size, step=1):
            def decorate(f):
                def wrapper(*args, **kwargs):
                    source = iter(f(*args, **kwargs))
                    window = tuple(islice(source, size))
                    while len(window) == size:
                        yield window
                        if step > size:
                            for _ in islice(source, step - size):
                                pass
                        tail = window[step:]
                        window = tail + tuple(islice(source, size - len(tail)))
                return wrapper
            return decorate
        """,
        T("Overlapping windows", "list(windowed(3)(lambda: iter('abcd'))())", [("a", "b", "c"), ("b", "c", "d")]),
        T("Gaps and incomplete tail", "list(windowed(2, 3)(lambda *, n: range(n))(n=7))", [(0, 1), (3, 4)]),
        T("Short or empty source", "(list(windowed(3)(lambda: [1, 2])()), list(windowed(1)(lambda: [])()))", ([], [])),
        T("Pull only through each window boundary", "(isgenerator(g), seen[:], next(g), seen[:], next(g), seen)", (True, [], (0, 1), [0, 1], (3, 4), [0, 1, 2, 3, 4]), """
        from inspect import isgenerator
        from itertools import count
        seen = []
        def source():
            for i in count():
                seen.append(i)
                yield i
        g = windowed(2, 3)(source)()
        """))

    add("advanced", S, "prune_tree(tree, keep)", "Prune a dictionary tree from the leaves", "Bottom-up DFS · fresh branches",
        """Return a new nested dictionary. Keep a non-dictionary leaf value only if keep(path, value) is true, where path is the tuple of keys from the root.
Remove branches that end up empty. The root is always a dictionary, possibly empty. Call keep once per leaf in depth-first insertion order. Do not change any original dictionary.""",
        "先得到子分支清理后的结果。子分支里还有内容时才放进新字典。",
        "路径在下降时加键，保留决定在返回时完成。目录和叶子有不同判断：目录看新字典是否为空，叶子只看 keep 的结果。值为 0 或 None 也能留下。",
        """
        def prune_tree(tree, keep):
            def prune(branch, path):
                result = {}
                for key, value in branch.items():
                    child_path = path + (key,)
                    if isinstance(value, dict):
                        child = prune(value, child_path)
                        if child:
                            result[key] = child
                    elif keep(child_path, value):
                        result[key] = value
                return result
            return prune(tree, ())
        """,
        T("Remove empty ancestors", "prune_tree({'a': {'b': {'v': 1}}, 'x': {'v': 2}, 'empty': {}}, lambda p,v: v % 2 == 0)", {"x": {"v": 2}}),
        T("Test the full path", "prune_tree({'a': {'x': 0, 'y': None}, 'x': 3}, lambda p,v: p == ('a','x'))", {"a": {"x": 0}}),
        T("Predicate call order", "(out, calls)", ({"z": {"q": 1}, "a": 2}, [("z", "q"), ("a",)]), """
        calls = []
        def keep(path, value):
            calls.append(path)
            return True
        out = prune_tree({'z': {'q': 1}, 'a': 2}, keep)
        """),
        T("Branches are independent", "(out, tree)", ({"a": {"v": 9}}, {"a": {"v": 2}, "b": 3}), """
        tree = {'a': {'v': 2}, 'b': 3}
        out = prune_tree(tree, lambda path, value: value < 3)
        out['a']['v'] = 9
        """))

    add("advanced", C, "limit_total(limit)", "Share a yield budget across calls", "Global budget · interleaved streams",
        """Return a decorator. Each decorated function can emit at most limit values in total across all of its generators, in the order the consumer requests them. Each generator reads from its own source; the budget belongs to the decorated function.
Assume limit >= 0. With no budget left, end without calling the original function or reading another source item. Exhaustion or abandonment does not consume unused budget. Reusing the decorator for another function gives a separate budget.""",
        "读源之前先检查预算。每次恢复生成器时，其他生成器可能已经用完额度。",
        "把 remaining 放在 decorate(f) 内。wrapper 先检查是否值得创建源，每轮再在 next(source) 前判断额度。只在实际拿到值时扣减。用 for 直接循环源，恢复后会先拿下一项，容易多读。",
        """
        def limit_total(limit):
            def decorate(f):
                remaining = limit
                def wrapper(*args, **kwargs):
                    nonlocal remaining
                    if not remaining:
                        return
                    source = iter(f(*args, **kwargs))
                    missing = object()
                    while remaining:
                        value = next(source, missing)
                        if value is missing:
                            return
                        remaining -= 1
                        yield value
                return wrapper
            return decorate
        """,
        T("Budget follows advance order", "(next(b), next(a), list(b), list(a), list(f(range(9))))", (8, 0, [9], [], []), """
        f = limit_total(3)(iter)
        a = f(range(4))
        b = f(range(8, 12))
        """),
        T("No call or pull after budget", "(seen[:], list(a), list(b), seen)", ([], [3, 4], [], ["call", 3, 4]), """
        seen = []
        def src():
            seen.append('call')
            def values():
                for item in range(3, 10):
                    seen.append(item)
                    yield item
            return values()
        f = limit_total(2)(src)
        a = f()
        b = f()
        """),
        T("Shared factory, different budgets", "(list(a()), list(b()), list(a()))", ([1], [2], []), """
        dec = limit_total(1)
        a = dec(lambda: [1, 2])
        b = dec(lambda: [2, 3])
        """),
        T("Zero budget and empty input", "(list(limit_total(0)(lambda: 1/0)()), list(f([])), list(f([None, 2])))", ([], [], [None]), "f = limit_total(1)(iter)"))

    add("final", C, "call_timeline(f)", "Turn a recursive call into an event stream", "Lazy top-level call · immediate nested returns",
        """Decorate a normally returning function that may call itself through its decorated name. An outer call returns a generator without executing the original function. At the first advance, run the whole recursive computation and capture two events per call.
On entering a call, record ('enter', depth). After the original call returns, record ('leave', depth, return_value). Depth starts at 0. Emit events in chronological order. Nested calls must return their original values immediately, so they can be used in expressions.
Forward all arguments. Two generators from the same decorated function may be advanced in any order and their events must remain independent. Assume no mutual recursion and no exceptions from the original function.""",
        "同一个 wrapper 需要根据上下文返回两种东西。想想在哪个函数里放 yield，才不会改变递归层的返回类型。",
        "wrapper 保持普通函数。外层调用返回 deferred()，第一次 next 才在闭包里放入一份 events。递归进入时由 run() 负责记 enter、调用 f、记 leave。计算结束立刻释放 active，再产出事件，所以另一个生成器能在第一个读到一半时独立启动。",
        """
        def call_timeline(f):
            active = None
            depth = 0

            def run(args, kwargs):
                nonlocal depth
                current = depth
                active.append(("enter", current))
                depth += 1
                result = f(*args, **kwargs)
                depth -= 1
                active.append(("leave", current, result))
                return result

            def wrapper(*args, **kwargs):
                if active is not None:
                    return run(args, kwargs)

                def deferred():
                    nonlocal active
                    events = []
                    active = events
                    run(args, kwargs)
                    active = None
                    yield from events

                return deferred()
            return wrapper
        """,
        T("Entry and exit through two branches", "list(f(2))", [("enter", 0), ("enter", 1), ("leave", 1, 1), ("enter", 1), ("leave", 1, 0), ("leave", 0, 1)], """
        @call_timeline
        def f(n):
            return n if n < 2 else f(n - 1) + f(n - 2)
        """),
        T("Eager computation on first advance, with no early call", "(isgenerator(g), log[:], next(g), log[:], list(g))", (True, [], ("enter", 0), [2, 1, 0], [("enter", 1), ("enter", 2), ("leave", 2, 1), ("leave", 1, 2), ("leave", 0, 4)]), """
        from inspect import isgenerator
        log = []
        @call_timeline
        def f(*, n):
            log.append(n)
            return 1 if n == 0 else f(n=n - 1) * 2
        g = f(n=2)
        """),
        T("Overlapping generators", "(next(a), list(b), list(a))", (("enter", 0), [("enter", 0), ("leave", 0, 0)], [("enter", 1), ("leave", 1, 0), ("leave", 0, 1)]), """
        @call_timeline
        def f(n):
            return n if not n else f(n-1)+1
        a, b = f(1), f(0)
        """),
        T("Multiple calls and original output", "(list(b), list(a))", ([("enter", 0), ("leave", 0, None)], [("enter", 0), ("leave", 0, None)]), """
        @call_timeline
        def f(x):
            print(x)
        a, b = f('a'), f('b')
        """, "b\na\n"))

    add("final", C, "replay_stream(key)", "Replay a single live stream to many consumers", "Shared cache · independent cursors · argument keys",
        """Return a decorator for functions producing iterables. Each call returns a generator starting at position zero. Generators whose arguments produce the same hashable key share exactly one source and its cache, but keep independent read positions.
Compute the key on the decorated call. Start the original source only when a generator for that key is first advanced, using that generator's original arguments. Replay cached values to slower readers and later calls. Pull at most one new value when a reader reaches the end of the cache. Remember exhaustion and never restart the source, even if it is empty.
Different keys and different decorated functions are independent. Assume sources complete normally, with no re-entrant calls.""",
        "分清两份状态。每个键共用源和缓存，每个返回的生成器有自己的 index。",
        "普通 wrapper 在调用时计算键，内层 reader 等到第一次 next 才创建该键的条目。读过的位置从缓存拿，只有站在缓存尾部的读者才推进共享源。用一个明确的耗尽标记保存结束状态，空流也会保留条目。谁先 next 谁决定实际使用哪份参数。",
        """
        def replay_stream(key):
            def decorate(f):
                streams = {}
                missing = object()

                def wrapper(*args, **kwargs):
                    marker = key(*args, **kwargs)

                    def reader():
                        if marker not in streams:
                            streams[marker] = {"source": iter(f(*args, **kwargs)), "cache": []}
                        stream = streams[marker]
                        cache = stream["cache"]
                        index = 0
                        while True:
                            if index == len(cache):
                                if stream["source"] is None:
                                    return
                                item = next(stream["source"], missing)
                                if item is missing:
                                    stream["source"] = None
                                    return
                                cache.append(item)
                            yield cache[index]
                            index += 1
                    return reader()
                return wrapper
            return decorate
        """,
        T("Reader that advances first chooses arguments", "(isgenerator(a), log[:], next(b), next(a), list(b), list(a), list(f(x=1)), log)", (True, [], 9, 9, [10], [10], [9, 10], [9]), """
        from inspect import isgenerator
        log = []
        @replay_stream(lambda *, x: x % 2)
        def f(*, x):
            log.append(x)
            return iter([x, x+1])
        a = f(x=1)
        b = f(x=9)
        """),
        T("Interleaved readers pull each item once", "(next(a), next(a), next(b), next(a), list(b), pulls)", (0, 1, 0, 2, [1, 2, 3], [0, 1, 2, 3]), """
        pulls = []
        @replay_stream(lambda: ())
        def f():
            for x in range(4):
                pulls.append(x)
                yield x
        a, b = f(), f()
        """),
        T("Empty sources are remembered across later calls", "(list(a), list(b), list(f(5)), list(f(6)), log)", ([], [], [], [], [5, 6]), """
        log = []
        @replay_stream(lambda x: x)
        def f(x):
            log.append(x)
            return []
        a, b = f(5), f(5)
        """),
        T("Key evaluated now and caches stay independent", "(events[:], next(g), next(h), events)", ([1, 2], None, 2, [1, 2]), """
        events = []
        def key(x):
            events.append(x)
            return 0
        dec = replay_stream(key)
        a = dec(lambda x: [None])
        b = dec(lambda x: [x])
        g, h = a(1), b(2)
        """),
        T("Infinite streams stay lazy", "(next(a), next(a), next(b), reads)", (0, 1, 0, [0, 1]), """
        from itertools import count
        reads = []
        @replay_stream(lambda: 0)
        def f():
            for item in count():
                reads.append(item)
                yield item
        a, b = f(), f()
        """))
