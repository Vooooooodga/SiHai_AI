"""Local source edits for the v1.2.0 Mac scheduler. No file or process I/O."""


def scheduler(text: str) -> str:
    """Balance task accounting and admit slab allocations only as a pair."""
    crlf = '\r\n' in text
    if crlf:
        if '\n' in text.replace('\r\n', ''):
            raise ValueError('Mixed scheduler line endings')
        text = text.replace('\r\n', '\n')

    def once(old: str, new: str) -> None:
        nonlocal text
        if text.count(old) != 1:
            raise ValueError(f'Unreviewed v1.2.0 Mac scheduler near {old[:58]!r}')
        text = text.replace(old, new, 1)

    # Require the inspected functions and their order. Never search for
    # generic increments or change the completion state of a failed task.
    anchors = (
        'struct alignas(kAppleCacheLine) MacSchedulerState {',
        'void* hk_TaskSlabAlloc(void* this_slab, size_t size, uint32_t align) {',
        'void hk_TaskSlabFree(void* this_slab, void* ptr) {',
        'void hk_ExecuteTask(void* worker_raw, void* task_raw) {',
        'const int32_t prev_exec = exec_cnt->fetch_add(1, std::memory_order_seq_cst);',
        'exec_cnt->fetch_add(-1, std::memory_order_acq_rel);',
        'uint32_t hk_WorkerPopOrWait(void* worker_raw, void** out_task) {',
        'const bool taskslab_on   = mac_env_bool("MTS_OPT_TASKSLAB", master_on);',
        'const bool ok_a = install_mac_sched_detour(',
        'const bool ok_f = install_mac_sched_detour(',
        'if (!ok_a || !ok_f) {',
        'void shutdown_opt_mac_scheduler() {',
    )
    previous = -1
    for anchor in anchors:
        pos = text.find(anchor)
        if pos <= previous or text.count(anchor) != 1:
            raise ValueError(f'Unexpected v1.2.0 scheduler layout near {anchor!r}')
        previous = pos

    # Keep the normal decrement at its original position. Unwinding after
    # a wake or task error also releases the count, without reporting success.
    once(anchors[4], anchors[4] + """
    struct SihaiExecCount {
        std::atomic<int32_t>* counter;
        void release() noexcept {
            if (counter) {
                counter->fetch_sub(1, std::memory_order_acq_rel);
                counter = nullptr;
            }
        }
        ~SihaiExecCount() noexcept { release(); }
    } sihai_count{exec_cnt};""")
    once('        ' + anchors[5] + '\n    } catch (...) {',
         '        sihai_count.release();\n    } catch (...) {')

    # Startup options express intent. Only successful initialization of
    # both operations publishes availability to worker threads.
    once('bool                  taskslab_on          = false;',
         'std::atomic<bool>     taskslab_on{false};')
    once('g_sched.taskslab_on    = taskslab_on;',
         'g_sched.taskslab_on.store(false, std::memory_order_release);')
    init = 'if (g_sched.taskslab_on) {\n        if (g_sched.task_slab.init()) {'
    once(init, init.replace('g_sched.taskslab_on', 'taskslab_on'))
    once('if (!ok_a || !ok_f) {\n                g_sched.taskslab_on = false;\n            }',
         'g_sched.taskslab_on.store(ok_a && ok_f, std::memory_order_release);')
    once(anchors[1] + '\n    void* p = g_sched.task_slab.try_alloc(size, align);',
         anchors[1] + """
    if (!g_sched.taskslab_on.load(std::memory_order_acquire))
        return g_sched.orig_taskslab_alloc(this_slab, size, align);
    void* p = g_sched.task_slab.try_alloc(size, align);""")
    once('if (g_sched.task_slab.try_free(ptr)) {',
         'if (g_sched.taskslab_on.load(std::memory_order_acquire) && '
         'g_sched.task_slab.try_free(ptr)) {')
    # No later reader for the second attempt's local result. The existing
    # module counters still record whether this call succeeded.
    once('if (!worker_trampoline_hooked) {\n            worker_trampoline_hooked = ',
         'if (!worker_trampoline_hooked) {\n            (void)')
    return text.replace('\n', '\r\n') if crlf else text
