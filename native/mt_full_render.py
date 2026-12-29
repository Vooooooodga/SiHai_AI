"""Apply the render-pool lifetime fix to an in-memory v1.2.0 source copy."""


def render(text: str) -> str:
    # A worker may still need mutex_ to claim the last published generation.
    # Serialize the publisher and shutdown separately, never the workers.
    anchors = (
        'class alignas(kAppleCacheLine) MacRenderWorkerPool {',
        '    void configure(uint32_t total_threads) noexcept {',
        '    void run_parallel(TaskFn fn, void* ctx, uint32_t max_workers) noexcept {',
        '        ensure_started();',
        '        remaining_.store(bg, std::memory_order_release);',
        '        while (remaining_.load(std::memory_order_acquire) != 0u) {',
        '    void shutdown() noexcept {',
        '        stopping_.store(true, std::memory_order_release);',
        '            pthread_join(t, nullptr);',
        '        stopping_.store(false, std::memory_order_release);',
        '            if (self->stopping_.load(std::memory_order_acquire)) {',
        '            self->remaining_.fetch_sub(1u, std::memory_order_release);',
        '    pthread_mutex_t         mutex_ = PTHREAD_MUTEX_INITIALIZER;',
        'MacRenderRuntime g_mr{};',
    )
    if 'sh_dispatch_' in text or any(text.count(line + '\n') != 1 for line in anchors):
        raise ValueError('Review Mac render worker pool before applying the drain fix')
    positions = [text.index(line + '\n') for line in anchors]
    if positions != sorted(positions):
        raise ValueError('Mac render worker pool lifecycle changed')

    # The dispatcher owns the gate from before lazy startup through the
    # original remaining_ == 0 wait. A nested caller runs its own slice
    # inline instead of overwriting the in-flight stack context.
    # shutdown() explicitly joins the workers. Keep the vector that stores
    # their handles alive even if static destruction precedes this callback.
    text = text.replace(anchors[13], '[[clang::no_destroy]] ' + anchors[13])
    text = text.replace(anchors[12], '''    pthread_mutex_t sh_dispatch_gate_ = PTHREAD_MUTEX_INITIALIZER;
    struct DispatchRelease {
        pthread_mutex_t* gate;
        ~DispatchRelease() { pthread_mutex_unlock(gate); }
    };
''' + anchors[12])
    text = text.replace(anchors[3], '''#if defined(__APPLE__)
        if (stopping_.load(std::memory_order_acquire) ||
            pthread_mutex_trylock(&sh_dispatch_gate_) != 0) {
            fn(ctx, 0u, 1u);
            return;
        }
        DispatchRelease release{&sh_dispatch_gate_};
#endif
''' + anchors[3])
    text = text.replace(anchors[7], '''#if defined(__APPLE__)
        pthread_mutex_lock(&sh_dispatch_gate_);
        DispatchRelease release{&sh_dispatch_gate_};
#endif
''' + anchors[7])
    # Keep late calls serial. Only explicit configuration reopens the pool;
    # a new worker starts with seen_gen == 0 and must not replay a stale job.
    text = text.replace(anchors[9], '        gen_.store(0u, std::memory_order_release);')
    text = text.replace(anchors[1], anchors[1] + '\n' + anchors[9])

    # Treat absent GUI callbacks as invisible / no pre-render. Check both
    # the normal and flattened traversals. This cannot validate stale nodes.
    for old, new, count in (
        ("should_render = (reinterpret_cast<BoolFn>(f_sr)",
         "should_render = f_sr && (reinterpret_cast<BoolFn>(f_sr)", 1),
        ("if (f_v48 != cb.fn_ret_false || cb.fn_ret_false == 0u)",
         "if (f_v48 && f_v48 != cb.fn_ret_false)", 1),
        ("visible = reinterpret_cast<VisFn>(f_vis)(node);",
         "visible = f_vis ? reinterpret_cast<VisFn>(f_vis)(node) : 0u;", 1),
        ("has_vis_children = (reinterpret_cast<VisFn>(f_cvis)",
         "has_vis_children = f_cvis && (reinterpret_cast<VisFn>(f_cvis)", 1),
        ("visible = reinterpret_cast<VisFn>(vt[0x80 / 8])(node);",
         "visible = vt[0x80 / 8] ? reinterpret_cast<VisFn>(vt[0x80 / 8])(node) : 0u;", 2),
        ("has_vis_children = (reinterpret_cast<VisFn>(vt[0x2c0 / 8])",
         "has_vis_children = vt[0x2c0 / 8] && (reinterpret_cast<VisFn>(vt[0x2c0 / 8])", 2),
    ):
        if text.count(old) != count:
            raise ValueError("Review Mac GUI visibility callbacks")
        text = text.replace(old, new)
    return text
