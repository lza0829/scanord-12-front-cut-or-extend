`include "timing_params.vh"

// Front-porch classification (cut vs still-active).
//
// 两种互斥归类，由 mode_cut 选择（与 harness/front_class.py、
// policies/front_cut|front_extend 同一口径）：
//   mode_cut = 1（cut / 即灭）：处于前肩段 in_front 时，原始有效标记 de_raw
//                               必须被置为无效，de_adj = 0；有效集合不含前肩。
//   mode_cut = 0（extend / 仍算有效）：前肩段内标记保持有效，de_adj = de_raw；
//                               有效集合把整段前肩包含在内。
// 非前肩段（同步/后肩/严格有效窗）一律原样透传，因此后肩尾窗口起点
// （H_SYNC_W + H_BACK_W）这一旧规矩在两种归类下都不变。
//
// 纯组合 assign，无锁存器，可被 yosys 综合。
module front_class (
    input  wire de_raw,
    input  wire in_front,
    input  wire mode_cut,
    output wire de_adj
);
    assign de_adj = de_raw & ~(in_front & mode_cut);
endmodule
