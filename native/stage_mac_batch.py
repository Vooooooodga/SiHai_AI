"""Stage either the isolated AI trial or the six-module Mac stability build.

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
    # Both builds retain the existing two parallel-for entry points.
    # Do not enable LPT sorting, pathfinding changes or render scheduling.
    data = once(data, "if (!master && !bypass_on && !lpt_on && !opinion_on && !bypass_cache_on) {",
                """const bool sihai_standalone = !master && !bypass_on && !lpt_on && !opinion_on && !bypass_cache_on;
    const bool sihai_trial = sihai::batch::begin(ctx.exe_base, ctx.log_fn, sihai_standalone);
    if (!master && !bypass_on && !lpt_on && !opinion_on && !bypass_cache_on && !sihai_trial) {""")
    # Pure batch mode never installs path or opinion optimizations. Do not
    # allocate their thread caches or lock their retired path snapshots.
    # Keep initialization and shutdown paired. All other modes retain both.
    data = once(data, "if (posix_memalign(&raw_mem, kAppleCacheLine, sizeof(MacAiThreadCache)",
                "if (!sihai::batch::batchOnly() && posix_memalign(&raw_mem, kAppleCacheLine, sizeof(MacAiThreadCache)")
    outer_gc = "        gc_retired_snapshots_single_threaded();\n        g_ai.ai_tick_gen.fetch_add"
    if data.count(outer_gc) != 2:
        raise ValueError("Review both AI batch cleanup paths")
    data = data.replace(outer_gc, outer_gc.replace("gc_retired_", "if (!sihai::batch::batchOnly()) gc_retired_"))
    data = once(data, "if (local_ctx.task_pool) {",
                "if (!sihai::batch::batchOnly() && local_ctx.task_pool) {")
    data = once(data, "void shutdown_opt_mac_ai() {\n    if (!g_ai.enabled) return;",
                """void shutdown_opt_mac_ai() {
    sihai::batch::stopAccepting();
    if (sihai::batch::batchOnly()) return;
    if (!g_ai.enabled) return;""")
    data = once(data, "if (bypass_on || bypass_cache_on || lpt_on) {",
                "if (bypass_on || bypass_cache_on || lpt_on || sihai_trial) {")
    data = once(data, "const bool shield_main_render =\n        (prev_depth == 0u)",
                "const bool shield_main_render =\n        !sihai::batch::enabled() && (prev_depth == 0u)")
    # Retain the stock dispatch and the host's checked registration API.
    # Never give the ordinary observer or the full-MT build an order callback.
    for call in ("        g_ai.orig_ai_tpt1(ctx_to_pass, arr_ptr, render_desc);",
                 "        g_ai.orig_ai_tptn(arr_ptr, begin, end, mode, prof_desc);"):
        data = once(data, call, """#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
        sihai::batch::MusterWindow window(
            prev_depth == 0 && pthread_main_np() && begin == 0 && end > 0 && end <= 4096
                ? g_ai.ai_tick_gen.load(std::memory_order_acquire) : 0u);
#endif
""" + call)
    tag = "reinterpret_cast<void**>(&g_ai.orig_ai_tpt1));"
    data = once(data, tag, tag + """
#if defined(SIHAI_MAC_FRONTIER_TRIAL) && SIHAI_MAC_FRONTIER_TRIAL == 1
        if (sihai_trial && sihai::batch::frontierTrial) {
            using namespace sihai::batch;
            auto probe = [&](const char* name, Address rva, const std::uint8_t* signature,
                             void* callback, void** original) {
                if (g_ai.hooks_failed || !g_ai.orig_ai_tpt1 || !g_ai.orig_ai_tptn) return;
                MacAiHookSpec spec{name, rva, {}, 12};
                std::memcpy(spec.expected_sig, signature, 12);
                install(spec,callback,original);
            };
            probe("sihai_ai_inbox",layout::appendAI,layout::appendSignature,
                  reinterpret_cast<void*>(&actions::receive),reinterpret_cast<void**>(&actions::original));
            if (surveyTrial && actions::original) {
                probe("sihai_survey_sort",layout::surveySort,layout::surveySortSignature,
                      reinterpret_cast<void*>(&survey::rank),reinterpret_cast<void**>(&survey::stockRank));
                if (survey::stockRank)
                    probe("sihai_survey_plan",layout::surveyPlan,layout::surveyPlanSignature,
                          reinterpret_cast<void*>(&survey::plan),reinterpret_cast<void**>(&survey::stockPlan));
            } else if (claimTrial && actions::original) {
                probe("sihai_claim_score",layout::claimScore,layout::claimScoreSignature,
                      reinterpret_cast<void*>(&frontier::claim),reinterpret_cast<void**>(&frontier::stockScore));
            } else if (actions::original) {
                probe("sihai_site_open",layout::outpostOpen,layout::outpostOpenSignature,
                      reinterpret_cast<void*>(&frontier::opening),reinterpret_cast<void**>(&frontier::stockOpen));
                probe("sihai_site_last",layout::outpostLast,layout::outpostLastSignature,
                      reinterpret_cast<void*>(&frontier::last),reinterpret_cast<void**>(&frontier::stockLast));
                if (frontier::stockOpen && frontier::stockLast)
                    probe("sihai_site_pick",layout::outpostPick,layout::outpostPickSignature,
                          reinterpret_cast<void*>(&frontier::pick),reinterpret_cast<void**>(&frontier::stockPick));
            }
            const bool ready = (surveyTrial ? survey::stockPlan!=nullptr :
                                claimTrial ? frontier::stockScore!=nullptr : frontier::stockPick!=nullptr)
                               && !g_ai.hooks_failed;
            if (!ready) stopAccepting();
            record(surveyTrial ? "SH_SURVEY ready=%u run=%llu mode=%s" :
                   claimTrial ? "SH_CLAIM ready=%u run=%llu mode=%s" : "SH_SITE ready=%u run=%llu mode=%s", unsigned(ready),
                   static_cast<unsigned long long>(expectedRun),frontierChange ? "once" : "control");
        }
#endif
#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
        if (sihai_trial && sihai::batch::musterTrial) {
            using namespace sihai::batch;
            MacAiHookSpec ship{"sihai_ship_review", layout::evaluateShip, {}, 12};
            MacAiHookSpec demand{"sihai_ship_demand", layout::demand, {}, 12};
            std::memcpy(ship.expected_sig, layout::evaluateShipSignature, sizeof(ship.expected_sig));
            std::memcpy(demand.expected_sig, layout::demandSignature, sizeof(demand.expected_sig));
            if (g_ai.hooks_failed == 0 && g_ai.orig_ai_tpt1 && g_ai.orig_ai_tptn) {
                install(demand, reinterpret_cast<void*>(&readDemand),
                        reinterpret_cast<void**>(&originalDemand));
                if (originalDemand && g_ai.hooks_failed == 0)
                    install(ship, reinterpret_cast<void*>(&reviewShips),
                            reinterpret_cast<void**>(&originalReview));
            }
            const bool ready = originalReview && originalDemand && !g_ai.hooks_failed;
            if (!ready) stopAccepting();
            record("SH_MUSTER ready=%u run=%llu", unsigned(ready),
                   static_cast<unsigned long long>(expectedRun));
        }
#endif""")
    # Only on the outer caller, after its original synchronous return. Take
    # the unsorted array and re-resolve the exact country generation via MT.
    for suffix, branch in (("n", "N"), ("1", "1")):
        anchor = ("g_ai.orig_ai_tptn(arr_ptr, begin, end, mode, prof_desc);" if suffix == "n"
                  else "g_ai.orig_ai_tpt1(ctx_to_pass, arr_ptr, render_desc);")
        anchor += "\n    }\n\n    g_ai.in_update_ai.fetch_sub"
        observer = """
    if (prev_depth == 0u && sihai::batch::accepting() && arr_ptr && *arr_ptr &&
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
    parser.add_argument("--full-mt", action="store_true",
                        help="Mac v1.2.0 stability changes only. Excludes all SiHai callbacks.")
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
        if args.full_mt:
            from mt_full_lifetime import lifetime
            from mt_full_render import render
            from mt_full_scheduler import scheduler
            lifetime(parts)
            for module, transform in (("scheduler", scheduler), ("render", render)):
                name = f"opt_mac_{module}.cpp"
                parts[name] = transform(parts[name].decode("utf-8")).encode("utf-8")
            # A failed compare_exchange updates its expected argument.
            pop = parts["opt_mac_popmod.cpp"]
            tag = b"uint64_t cur_tag = g_elided_slots[slot_idx].load"
            pop = once(pop, b"const " + tag, tag)
            parts["opt_mac_popmod.cpp"] = once(
                pop, b"const_cast<uint64_t&>(cur_tag), 0u", b"cur_tag, 0u")
        else:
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
