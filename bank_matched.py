def write_bank(add, T):
    D, G, C, S = "decorator", "generator", "combined", "data"

    def base(track, *args):
        add("matched", track, *args)

    base(D, "collapse_neighbors(f)", "Collapse adjacent duplicates", "Iterable → list · equality",
         """Write a decorator for a function returning an iterable. Return a list after replacing each consecutive run of equal items with its first item.
Use Python equality. Equal items in different runs must remain. Items need not be hashable. Forward all arguments unchanged.""",
         "只和上一个保留下来的元素比较，历史上出现过的元素还可能再次保留。",
         "用列表同时保存答案和上一组的代表。先检查列表是否为空，再和 result[-1] 比较。空迭代器、不可哈希元素和隔开后重复出现的值正好能区分这种做法与集合去重。",
         """
         def collapse_neighbors(f):
             def wrapper(*args, **kwargs):
                 result = []
                 for item in f(*args, **kwargs):
                     if not result or item != result[-1]:
                         result.append(item)
                 return result
             return wrapper
         """,
         T("Separated runs", "collapse_neighbors(lambda: [1, 1, 2, 1, 1])()", [1, 2, 1]),
         T("Unhashable values", "collapse_neighbors(lambda: [[1], [1], [], [1]])()", [[1], [], [1]]),
         T("Empty iterator", "collapse_neighbors(lambda: iter(()))()", []),
         T("Keyword forwarding", "collapse_neighbors(lambda *, text: iter(text))(text='aaabbaa')", ["a", "b", "a"]))

    base(S, "group_positions(items)", "Build an index of positions", "dict · enumerate",
         """Return a dictionary mapping each distinct item in the input iterable to a list of its zero-based positions.
Preserve the order in which keys first appear. All items are hashable and the input may be a one-shot iterator.""",
         "enumerate 会同时给你下标和值。在字典中为每个值单独建一个列表。",
         "用 setdefault(item, []) 找到或建立桶。Python 字典按插入顺序遍历，所以不需要再排序。相同元素的下标按遍历顺序进入同一桶。",
         """
         def group_positions(items):
             result = {}
             for index, item in enumerate(items):
                 result.setdefault(item, []).append(index)
             return result
         """,
         T("Repeated keys", "group_positions('baba')", {"b": [0, 2], "a": [1, 3]}),
         T("Insertion order", "list(group_positions(iter([3, 1, 3, 2])))", [3, 1, 2]),
         T("Empty input", "group_positions([])", {}),
         T("Tuple keys", "group_positions([(1, 2), (2, 1), (1, 2)])", {(1, 2): [0, 2], (2, 1): [1]}))

    base(C, "running_range(f)", "Running minimum and maximum", "Per-stream state · laziness",
         """Decorate a function producing an iterable of integers. The decorated function must return a generator yielding (minimum, maximum) for each prefix ending at a new item.
Pull exactly one source item per yielded pair. Calling the decorated function must not call the source function yet. Forward positional and keyword arguments.""",
         "每次只更新当前最小值和最大值。把状态放在一次生成器调用内部。",
         "wrapper 自身含 yield，因此调用时生成一个尚未执行的帧。第一次 next 才调用 f。每轮只读一个元素，直接产出两个边界。负数用 None 标记尚未初始化，避免把 0 算进范围。",
         """
         def running_range(f):
             def wrapper(*args, **kwargs):
                 low = high = None
                 for item in f(*args, **kwargs):
                     low = item if low is None else min(low, item)
                     high = item if high is None else max(high, item)
                     yield low, high
             return wrapper
         """,
         T("Changing bounds", "list(running_range(lambda: [4, 1, 7, 3])())", [(4, 4), (1, 4), (1, 7), (1, 7)]),
         T("Empty input", "list(running_range(lambda: [])())", []),
         T("Independent generators", "(next(a), next(b), next(a))", ((-5, -5), (9, 9), (-5, -2)), """
         f = running_range(lambda *, nums: iter(nums))
         a = f(nums=[-5, -2])
         b = f(nums=[9, 8])
         """),
         T("Real generator, deferred source", "(isgenerator(g), log[:], next(g), log)", (True, [], (8, 8), ["call", 8]), """
         from inspect import isgenerator
         log = []
         def numbers():
             log.append('call')
             def values():
                 for x in (8, 6):
                     log.append(x)
                     yield x
             return values()
         g = running_range(numbers)()
         """))

    base(G, "neighbor_pairs(items)", "Adjacent pairs from one pass", "Generator · one-shot iterable",
         """Write a generator yielding (previous, current) for each adjacent pair.
Pull no source items until the first advance. Never restart or materialize the input. An empty input or a single item yields nothing.""",
         "记住上一项。需要区分“还没有上一项”和“上一项恰好是 None”。",
         "用独立的 object() 当哨兵，并用 is 识别。首项只保存，从第二项开始产出。zip(items, items) 在迭代器上会交替拿走元素，无法形成有重叠的相邻对。",
         """
         def neighbor_pairs(items):
             missing = object()
             previous = missing
             for current in items:
                 if previous is not missing:
                     yield previous, current
                 previous = current
         """,
         T("Overlapping pairs", "list(neighbor_pairs(iter('abc')))", [("a", "b"), ("b", "c")]),
         T("None is data", "list(neighbor_pairs([None, 5, None]))", [(None, 5), (5, None)]),
         T("Short inputs", "(list(neighbor_pairs([])), list(neighbor_pairs([5])))", ([], [])),
         T("Laziness and type", "(isgenerator(g), log[:], next(g), log)", (True, [], (0, 1), [0, 1]), """
         from inspect import isgenerator
         log = []
         def source():
             for i in range(5):
                 log.append(i)
                 yield i
         g = neighbor_pairs(source())
         """))

    base(S, "leaf_paths(tree, target)", "Find matching leaf paths", "Nested dict · DFS · tuple paths",
         """A dictionary represents a tree. A dictionary value is a branch, and any other value is a leaf. Return the set of key tuples leading to leaves equal to target.
Keys are hashable and may have multiple characters or be integers. An empty dictionary has no leaves.""",
         "进入每个分支时接上 (key,)。把所有兄弟分支都跑完再返回。",
         "用 path + (key,) 得到新元组，旧路径因不可变而可直接传给其他兄弟。子节点是字典就继续 DFS，否则判断叶值。tuple(key) 会拆开字符串，整数键还会触发 TypeError。",
         """
         def leaf_paths(tree, target):
             result = set()
             def dfs(branch, path):
                 for key, value in branch.items():
                     child_path = path + (key,)
                     if isinstance(value, dict):
                         dfs(value, child_path)
                     elif value == target:
                         result.add(child_path)
             dfs(tree, ())
             return result
         """,
         T("Matching siblings", "leaf_paths({'left': {'deep': 3, 'wide': 3}, 'right': 3}, 3)", {("left", "deep"), ("left", "wide"), ("right",)}),
         T("Integer and long string keys", "leaf_paths({7: {'long': 'x'}, 'tail': 'x'}, 'x')", {(7, "long"), ("tail",)}),
         T("Branches are not leaves", "leaf_paths({'empty': {}, 'branch': {'x': 1}}, {})", set()),
         T("Unhashable target and empty tree", "(leaf_paths({'a': [1]}, [1]), leaf_paths({}, [1]))", ({("a",)}, set())))

    base(G, "stride_items(items, step, start=0)", "Sample an iterable by index", "Generator · enumerate · defaults",
         """Yield the items at zero-based positions start, start + step, start + 2 * step, and so on. Assume step >= 1 and start >= 0.
Use one pass with no prefetch beyond the item you are about to yield. The iterable may be infinite.""",
         "enumerate 的下标可以直接拿来做取模。先排除下标小于 start 的元素。",
         "用 (index - start) % step == 0 识别目标下标。不能先把输入转成 list，评测会用无限迭代器。每次 yield 前只读到当前被选中的元素。",
         """
         def stride_items(items, step, start=0):
             for index, item in enumerate(items):
                 if index >= start and (index - start) % step == 0:
                     yield item
         """,
         T("Default start", "list(stride_items('abcdef', 2))", ["a", "c", "e"]),
         T("Keyword offset", "list(stride_items(range(9), 3, start=2))", [2, 5, 8]),
         T("Start beyond end", "list(stride_items(iter([1, 2]), 1, 2))", []),
         T("Infinite input", "(isgenerator(g), next(g), next(g), next(g))", (True, 10, 14, 18), """
         from inspect import isgenerator
         from itertools import count
         g = stride_items(count(8), 4, 2)
         """))

    base(D, "count_equal_to(target)", "Count equal return values", "Decorator factory · nonlocal",
         """Return a decorator for non-recursive functions. After every call, print the cumulative number of return values equal to target, then return the original result.
Use ==, so target and results need not be hashable. Each decorated function has its own count, even when sharing one decorator factory result. Forward all arguments.""",
         "计数器应该在 decorate(f) 内、wrapper 外。",
         "工厂配置 target，一个 decorate(f) 对应一个新计数器。wrapper 用 nonlocal 更新次数。每次只调用一次 f，再用它的结果比较和返回。",
         """
         def count_equal_to(target):
             def decorate(f):
                 count = 0
                 def wrapper(*args, **kwargs):
                     nonlocal count
                     result = f(*args, **kwargs)
                     if result == target:
                         count += 1
                     print(count)
                     return result
                 return wrapper
             return decorate
         """,
         T("Accumulate and return", "(f(1), f(2), f(1))", (1, 2, 1), "f = count_equal_to(1)(lambda x: x)", "1\n1\n2\n"),
         T("Separate decorated functions", "(a(5), b(0), a(5), b(5))", (5, 0, 5, 5), """
         decorate = count_equal_to(5)
         a = decorate(lambda x: x)
         b = decorate(lambda x: x)
         """, "1\n0\n2\n1\n"),
         T("Unhashable value and kwargs", "f(x=[2])", [2], "f = count_equal_to([2])(lambda *, x: x)", "1\n"),
         T("Original print comes first", "f()", None, """
         @count_equal_to(None)
         def f():
             print('inside')
         """, "inside\n1\n"))

    base(S, "subtree_sizes(tree)", "Count leaves in every branch", "Postorder DFS · return values",
         """Return a dictionary mapping the key path of every dictionary branch to the number of non-dictionary leaves below it.
Include the root as () and include empty branches with count zero. A non-dictionary value counts as one leaf regardless of its contents.""",
         "每次 DFS 返回当前分支的叶子数。等子分支都返回后再写入当前记录。",
         "目录本身不算叶子。递归函数返回整数给父节点，同时把当前路径和结果写进同一个字典。子目录返回 0 也要保留路径。",
         """
         def subtree_sizes(tree):
             sizes = {}
             def dfs(branch, path):
                 total = 0
                 for key, value in branch.items():
                     if isinstance(value, dict):
                         total += dfs(value, path + (key,))
                     else:
                         total += 1
                 sizes[path] = total
                 return total
             dfs(tree, ())
             return sizes
         """,
         T("Mixed branches", "subtree_sizes({'a': {'x': 3, 'z': 4}, 'b': {}, 'c': 2})", {(): 3, ("a",): 2, ("b",): 0}),
         T("Empty root", "subtree_sizes({})", {(): 0}),
         T("List counts as one leaf", "subtree_sizes({9: {'b': [1, 2, 3]}})", {(): 1, (9,): 1}),
         T("Nested empty branches", "subtree_sizes({'a': {'b': {'c': {}}}})", {(): 0, ("a",): 0, ("a", "b"): 0, ("a", "b", "c"): 0}))

    base(D, "repeat_call(times)", "Repeat a function call", "Deferred calls · result list",
         """Return a decorator whose wrapper calls the original function exactly times times with the same arguments and returns the results in order.
Assume times >= 0. Apply no calls at decoration time. Each result must come from a separate invocation, even when the arguments repeat.""",
         "不要用 [f(...)] * times。先看这个表达式实际调用了 f 几次。",
         "列表推导式的表达式每轮求值一次，所以每次真正调用 f。times 为 0 时循环体不执行。保留 *args 和 **kwargs，避免限定可包装函数的签名。",
         """
         def repeat_call(times):
             def decorate(f):
                 def wrapper(*args, **kwargs):
                     return [f(*args, **kwargs) for _ in range(times)]
                 return wrapper
             return decorate
         """,
         T("Each call runs", "(f(), f(), log)", ([1, 2], [3, 4], [1, 2, 3, 4]), """
         log = []
         @repeat_call(2)
         def f():
             log.append(len(log) + 1)
             return log[-1]
         """),
         T("Zero calls", "repeat_call(0)(lambda: 1 / 0)()", []),
         T("Mixed arguments", "repeat_call(3)(lambda x, *, y: x - y)(5, y=9)", [-4, -4, -4]),
         T("Fresh results", "(len(out), out[0] is out[1])", (2, False), "out = repeat_call(2)(list)()"))

    base(C, "distinct_by(key)", "First item for each key", "Key function · lazy set membership",
         """Return a decorator for functions producing iterables. The decorated function returns a generator that yields the first original item for each distinct key(item), in source order.
Keys are hashable. Items may be unhashable. Defer the source call until the first advance and stop pulling at each emitted item.""",
         "集合保存 key(item)，但 yield 的是原始 item。",
         "把 seen 放进 wrapper 为每次迭代独立创建。先计算一次标记，首次见到就记下并产出原对象。用两个同时创建的流可以检验集合是否错放到共享闭包里。",
         """
         def distinct_by(key):
             def decorate(f):
                 def wrapper(*args, **kwargs):
                     seen = set()
                     for item in f(*args, **kwargs):
                         marker = key(item)
                         if marker not in seen:
                             seen.add(marker)
                             yield item
                 return wrapper
             return decorate
         """,
         T("Original values are emitted", "list(distinct_by(str.lower)(lambda: 'aABb')())", ["a", "B"]),
         T("Unhashable original items", "list(distinct_by(len)(lambda: [[5], [1], [], [2, 3]])())", [[5], [], [2, 3]]),
         T("Independent streams and kwargs", "(next(a), list(b), list(a))", ("x", ["X", "Y"], ["y"]), """
         f = distinct_by(str.lower)(lambda *, text: text)
         a = f(text='xXy')
         b = f(text='XXY')
         """),
         T("Infinite source", "(isgenerator(g), list(islice(g, 3)))", (True, [0, 1, 2]), """
         from inspect import isgenerator
         from itertools import count, islice
         g = distinct_by(lambda x: x % 3)(lambda: count())()
         """))

    base(S, "best_slice(nums, min_len=1, max_len=None)", "Best bounded contiguous slice", "Lists · indexing · tie-breaking",
         """For a list of at most 150 integers, return (sum, start, stop) for the nonempty contiguous slice with greatest sum and a length between min_len and max_len inclusive.
Stop is exclusive. If max_len is None, use len(nums). Break ties by smaller start, then smaller stop. Return None when no valid slice exists. Assume min_len >= 1 and max_len is None or at least 1.""",
         "固定左端点，右端点每次向右扩一个。按题目的平局顺序遍历即可。",
         "用 running sum 避免每次重新对切片求和。按 start、stop 升序枚举，只在严格变好时更新，平局自然保留更早的候选。用 None 初始化才能处理全负数组。",
         """
         def best_slice(nums, min_len=1, max_len=None):
             limit = len(nums) if max_len is None else max_len
             best = None
             for start in range(len(nums)):
                 total = 0
                 for stop in range(start + 1, min(start + limit, len(nums)) + 1):
                     total += nums[stop - 1]
                     if stop - start >= min_len and (best is None or total > best[0]):
                         best = (total, start, stop)
             return best
         """,
         T("Bounded length", "best_slice([2, -1, 4, 3], 2, 2)", (7, 2, 4)),
         T("All negative", "best_slice([-9, -3, -2])", (-2, 2, 3)),
         T("Tie on both indices", "best_slice([0, 0, 0])", (0, 0, 1)),
         T("Impossible", "(best_slice([]), best_slice([1, 2], 3), best_slice([1, 2], 2, 1))", (None, None, None)),
         T("Longer segment wins", "best_slice([2, -1, 3], min_len=1)", (4, 0, 3)))

    base(D, "report_depth(f)", "Report peak recursive depth", "Recursive wrapper · per-call reset",
         """Decorate a function that may call itself through its decorated name. Preserve each original return value. After each outermost call finishes, print the largest depth reached during that call.
The outermost call has depth 1. Recursive calls must not print their own summary. Forward all arguments. Calls complete normally.""",
         "分别记录当前深度和本轮最大深度。回到深度 0 时打印并清理最大值。",
         "进入 wrapper 时先加深度，再更新最大值。原函数返回后减深度，只有最外层减完才变回 0。所有递归层仍返回原来的标量，使调用者能继续完成加法或乘法。",
         """
         def report_depth(f):
             depth = peak = 0
             def wrapper(*args, **kwargs):
                 nonlocal depth, peak
                 depth += 1
                 peak = max(peak, depth)
                 result = f(*args, **kwargs)
                 depth -= 1
                 if depth == 0:
                     print(peak)
                     peak = 0
                 return result
             return wrapper
         """,
         T("Depth resets across roots", "(f(4), f(0), f(2))", (4, 0, 2), """
         @report_depth
         def f(n):
             return 0 if n == 0 else f(n - 1) + 1
         """, "5\n1\n3\n"),
         T("Branching depth, not call count", "f(4)", 3, """
         @report_depth
         def f(n):
             return n if n < 2 else f(n - 1) + f(n - 2)
         """, "4\n"),
         T("Keyword recursion and print order", "f(n=1)", 11, """
         @report_depth
         def f(*, n):
             print(n)
             return 10 if n == 0 else f(n=n - 1) + 1
         """, "1\n0\n2\n"),
         T("An ordinary function", "report_depth(lambda x: x)(None)", None, "", "1\n"))

    base(S, "range_totals(nums, queries)", "Answer half-open range sums", "Prefix sums · slicing conventions",
         """Return one sum per (left, right) query, in query order. A query covers indices left <= i < right.
Assume 0 <= left <= right <= len(nums). nums is a list of integers and queries may be any iterable. Use O(len(nums) + number of queries) time.""",
         "前缀列表先放一个 0。prefix[i] 表示前 i 项的和。",
         "用 prefix[right] - prefix[left] 抵消区间前面的项。Python 的半开切片 a[left:right] 正好和这个边界一致。空区间两端相同，直接得 0。",
         """
         def range_totals(nums, queries):
             prefix = [0]
             for number in nums:
                 prefix.append(prefix[-1] + number)
             return [prefix[right] - prefix[left] for left, right in queries]
         """,
         T("Mixed query lengths", "range_totals([3, -1, 4, 2], [(0, 4), (0, 0), (1, 3), (3, 4)])", [8, 0, 3, 2]),
         T("One-shot queries", "range_totals([4, -9], iter([(1, 2), (0, 2)]))", [-9, -5]),
         T("Empty lists", "(range_totals([], [(0, 0)]), range_totals([2], []))", ([0], [])),
         T("Many long queries", "set(range_totals([1] * 12000, [(0, 12000)] * 4000))", {12000}))

    base(C, "yield_at_depth(min_depth)", "Return values below a depth", "Recursive values · eager collection",
         """Return a decorator for a normally returning function that may recurse through its own decorated name. Its outer call must eagerly compute the entire call tree, then return a generator yielding the return values of calls at depth at least min_depth, in return order.
The outer call has depth 0. Inner recursive calls return their original values directly. A second outer call must work before the first generator is consumed. Assume min_depth >= 0, no mutual recursion, and that all calls finish normally.""",
         "wrapper 不能在函数体里直接写 yield。先收集，再把这一轮的列表交给另一段生成器代码。",
         "递归层得立刻拿到原值，说明 wrapper 本身必须是普通函数。记录进入时的深度，等 f 返回再 append，就得到后序。外层返回前清空闭包中的 active 引用，生成器拿着自己的列表，因此后续调用不会覆盖旧结果。",
         """
         def yield_at_depth(min_depth):
             def decorate(f):
                 active = None
                 depth = 0
                 def wrapper(*args, **kwargs):
                     nonlocal active, depth
                     root = active is None
                     if root:
                         active = []
                     current_depth = depth
                     depth += 1
                     result = f(*args, **kwargs)
                     depth -= 1
                     if current_depth >= min_depth:
                         active.append(result)
                     if root:
                         captured = active
                         active = None
                         return (value for value in captured)
                     return result
                 return wrapper
             return decorate
         """,
         T("Return order and depth", "list(f(4))", [1, 2, 3], """
         @yield_at_depth(1)
         def f(n):
             return 1 if n == 1 else f(n - 1) + 1
         """),
         T("Eager roots, independent generator values", "(isgenerator(a), log, list(b), list(a))", (True, [2, 1, 0, 0], [0], [0, 1, 2]), """
         from inspect import isgenerator
         log = []
         @yield_at_depth(0)
         def f(*, n):
             log.append(n)
             return 0 if n == 0 else f(n=n-1) + 1
         a = f(n=2)
         b = f(n=0)
         """),
         T("No call reaches required depth", "list(yield_at_depth(3)(lambda: 42)())", []),
         T("Branching calls", "list(f(2))", [1, 0, 1], """
         @yield_at_depth(0)
         def f(n):
             return n if n < 2 else f(n - 1) + f(n - 2)
         """))

    base(C, "batch_yields(size)", "Pack a stream into batches", "Generator decorator · fresh lists",
         """Return a decorator that turns each source iterable into a generator of fresh lists, each with size items except for a possible shorter final batch.
Assume size >= 1. A batch must be emitted as soon as it reaches size. Do not emit empty batches. Defer calling the original function until the first advance. Forward all arguments.""",
         "一批交出去后新建一个列表。不要把交出去的列表 clear 掉。",
         "装满后一边 yield，一边保留这个结果对象。恢复执行时把 batch 指向一个新列表，之前的批次不会被覆盖。循环结束后再判断有没有剩余。",
         """
         def batch_yields(size):
             def decorate(f):
                 def wrapper(*args, **kwargs):
                     batch = []
                     for item in f(*args, **kwargs):
                         batch.append(item)
                         if len(batch) == size:
                             yield batch
                             batch = []
                     if batch:
                         yield batch
                 return wrapper
             return decorate
         """,
         T("Incomplete final batch", "list(batch_yields(2)(lambda: range(5))())", [[0, 1], [2, 3], [4]]),
         T("Exact division and empty input", "(list(batch_yields(2)(lambda: 'ab')()), list(batch_yields(5)(lambda: [])()))", ([["a", "b"]], [])),
         T("Fresh batches and kwargs", "(first, second, first is second, isgenerator(g))", ([1], [2], False, True), """
         from inspect import isgenerator
         g = batch_yields(1)(lambda *, x: iter(x))(x=[1, 2])
         first = next(g)
         second = next(g)
         """),
         T("Only enough for one batch", "(seen[:], next(g), seen)", ([], [0, 1], [0, 1]), """
         seen = []
         def source():
             seen.append(0)
             def rest():
                 for x in range(1, 9):
                     seen.append(x)
                     yield x
             from itertools import chain
             return chain([0], rest())
         g = batch_yields(2)(source)()
         """))

    base(S, "common_members(groups)", "Members shared by every group", "Sets · intersection · iterables",
         """Return a set of the hashable items that appear in every group. groups may be a one-shot iterable and each group may also be a one-shot iterable.
Return an empty set when there are no groups. Repeated items inside a group have no extra effect.""",
         "先用第一组建立候选集合，然后逐组做交集。空迭代器用 next 的默认值处理。",
         "把 groups 转成迭代器，再用 next(it, ()) 拿第一组。intersection_update 可以直接读下一组。集合消除了单组中的重复计数。",
         """
         def common_members(groups):
             groups = iter(groups)
             common = set(next(groups, ()))
             for group in groups:
                 common.intersection_update(group)
             return common
         """,
         T("Repeated membership", "common_members([[1, 1, 2, 3], [2, 3, 4], [3, 2]])", {2, 3}),
         T("Empty outer and inner", "(common_members([]), common_members([[1], [], [1]]))", (set(), set())),
         T("One-shot iterators", "common_members(iter([iter('abc'), iter('bc'), iter('ab')]))", {"b"}),
         T("Tuple items", "common_members([[(1, 2), (1, 2), (2, 1)]])", {(1, 2), (2, 1)}))
