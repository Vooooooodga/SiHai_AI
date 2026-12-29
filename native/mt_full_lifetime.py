"""Process-exit lifetime changes for an isolated v1.2.0 Mac source copy.

Only for a library resident through process exit. This does not implement
live unload, disable callbacks, or establish that the game has joined them.
"""


def lifetime(parts: dict[str, bytes]) -> None:
    """Change two in-memory translation units only after all anchors match."""
    entry = parts["mac_entry.cpp"]
    ai = parts["opt_mac_ai.cpp"]

    def require_once(data: bytes, anchor: bytes) -> None:
        if data.count(anchor) != 1:
            raise ValueError(f"Review Mac v1.2.0 lifetime anchor {anchor[:68]!r}")

    # Keep the explicit shutdown APIs for an owner with a proven
    # quiescent module. The upstream orchestrator has only one caller.
    require_once(entry, b"static void mac_orchestrator_shutdown() noexcept {\n")
    require_once(entry, b"__attribute__((destructor))\nstatic void mts_mac_dylib_dtor() {\n"
                        b"    mac_orchestrator_shutdown();\n}")
    if entry.count(b"mac_orchestrator_shutdown(") != 2:
        raise ValueError("Review additional Mac shutdown callers")

    teardown = b""
    for module in ("daily_micro", "popmod", "ai", "distmatrix", "scheduler"):
        name = f"shutdown_opt_mac_{module}()".encode("ascii")
        require_once(parts[f"opt_mac_{module}.cpp"], b"\nvoid " + name + b" {\n")
        require_once(entry, name)
        teardown += (f"#if defined(MTS_MAC_HAS_{module.upper()})\n".encode("ascii")
                     + b"    " + name + b";\n#endif\n")
    require_once(entry, teardown)
    if entry.index(teardown) < entry.index(b"static void mac_orchestrator_shutdown("):
        raise ValueError("Unexpected location of Mac module cleanup")

    state = b"\nMacAiRuntimeState g_ai{};\n"
    require_once(ai, state)
    # Suppress the implicit cross-TU destructor as well as the explicit
    # cleanup. Merely removing the shutdown call still destroys the mutexes.
    retained = b"""
// The game may retain AI callbacks through exit. Keep locks, snapshots
// and worker state valid regardless of static destruction order.
#if !__has_attribute(no_destroy)
#error "Mac AI process lifetime requires Clang no_destroy"
#endif
[[clang::no_destroy]] MacAiRuntimeState g_ai{};
"""
    final_exit = b"""    // Process exit only. No worker join is guaranteed here. Do not
    // touch thread-local daily state, unmap population tables, or lock
    // and destroy AI caches, invalidate the distance callback or retire
    // scheduler TLS and slab storage. The OS reclaims them on exit.
"""
    parts.update({
        "mac_entry.cpp": entry.replace(teardown, final_exit, 1),
        "opt_mac_ai.cpp": ai.replace(state, retained, 1),
    })
