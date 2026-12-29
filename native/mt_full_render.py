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
    return text.replace(anchors[1], anchors[1] + '\n' + anchors[9])
