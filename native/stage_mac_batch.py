"""Stage a source-only addition to the Mac v1.2.0 AI module.

Inputs stay read-only. Does not fetch, execute, install or load anything.
Use the stock, unmodified Mac source directory from tom63001's c2954c5.
"""
import argparse
from pathlib import Path


def once(data, anchor, replacement):
    if data.count(anchor) != 1:
        raise ValueError(f"Unreviewed Mac AI source near {anchor[:55]!r}")
    return data.replace(anchor, replacement)


def extend(data):
    if "sihai::" in data:
        raise ValueError("Already integrated")
    data = once(data, '#include "opt_mac_ai.h"',
                '#include "opt_mac_ai.h"\n#include "mac_country_batch.hpp"')
    # The trial uses the existing two parallel-for entry points exclusively.
    # Do not enable LPT sorting, pathfinding changes or render scheduling.
    data = once(data, "if (!master && !bypass_on && !lpt_on && !opinion_on && !bypass_cache_on) {",
                """const bool sihai_trial = sihai::batch::begin(ctx.exe_base, ctx.log_fn);
    if (!master && !bypass_on && !lpt_on && !opinion_on && !bypass_cache_on && !sihai_trial) {""")
    data = once(data, "if (bypass_on || bypass_cache_on || lpt_on) {",
                "if (bypass_on || bypass_cache_on || lpt_on || sihai_trial) {")
    data = once(data, "const bool shield_main_render =\n        (prev_depth == 0u)",
                "const bool shield_main_render =\n        !sihai::batch::enabled() && (prev_depth == 0u)")
    # Only on the outer caller, after its original synchronous return. Take
    # the unsorted array and re-resolve the exact country generation via MT.
    for suffix, branch in (("n", "N"), ("1", "1")):
        anchor = ("g_ai.orig_ai_tptn(arr_ptr, begin, end, mode, prof_desc);" if suffix == "n"
                  else "g_ai.orig_ai_tpt1(ctx_to_pass, arr_ptr, render_desc);")
        anchor += "\n    }\n\n    g_ai.in_update_ai.fetch_sub"
        observer = """
    if (prev_depth == 0u && sihai::batch::enabled() && arr_ptr && *arr_ptr &&
        begin == 0 && end > 0 && end <= 4096 &&
        g_ai.update_ai_entry_depth.load(std::memory_order_acquire) == 1u &&
        g_ai.in_update_ai.load(std::memory_order_acquire) == 1u) {
        const auto base = g_ai.exe_base;
        const auto* pool = *reinterpret_cast<const uint8_t* const*>(base + mac_ai_rva::kGlobalCountryPoolPtr);
        const auto* nil = *reinterpret_cast<const uint8_t* const*>(base + mac_ai_rva::kGlobalNullCountryPtr);
        const auto generation = g_ai.ai_tick_gen.load(std::memory_order_acquire);
        const auto* countries = static_cast<void* const*>(*arr_ptr);
        sihai::batch::observe(generation, 'BRANCH', countries, end,
            [pool, nil](uint32_t id) noexcept {
                return lookup_pool_entity(pool, id, mac_ai_rva::kCountryHandleOffset, nil);
            });
    }
"""
        data = once(data, anchor, anchor.replace("\n\n    g_ai.in_update_ai.fetch_sub",
                    "\n" + observer.replace("BRANCH", branch) + "\n    g_ai.in_update_ai.fetch_sub"))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    src = args.source.resolve(strict=True)
    output = args.out.resolve()
    if output == src or output.is_relative_to(src) or args.out.is_symlink():
        parser.error("Use a new output directory outside the source")
    try:
        parts = {}
        for name in ("mac_module", "mac_entry", "mac_topology", "mac_hook", "mac_config",
                     "opt_mac_ai", "opt_mac_scheduler", "opt_mac_distmatrix",
                     "opt_mac_popmod", "opt_mac_daily_micro", "opt_mac_render"):
            for ext in (".h", ".cpp"):
                if (name, ext) in (("mac_module", ".cpp"), ("mac_entry", ".h")):
                    continue
                file = src / (name + ext)
                if file.is_symlink() or not file.is_file():
                    raise ValueError(f"Missing unlinked {file.name}")
                parts[file.name] = file.read_bytes()
        ai = "opt_mac_ai.cpp"
        parts[ai] = extend(parts[ai].decode("utf-8")).encode("utf-8")
        if (src / "LICENSE").is_file() and not (src / "LICENSE").is_symlink():
            parts["LICENSE"] = (src / "LICENSE").read_bytes()
        output.mkdir(mode=0o700)
        for name, data in parts.items():
            with (output / name).open("xb") as dest:
                dest.write(data)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
