`include "timing_params.vh"

// Top: scanline timing core (not a queue, not a renderer).
module scan_core #(
    // 前肩归类面：1 = cut 即灭（默认，与历史 de 口径一致）；0 = extend 仍算有效。
    // 软件侧的持久化选择见 harness/front_class.py（policies/front_class.selection），
    // 本参数让 RTL 侧也能在两套归类下被激励与综合核对。
    parameter FRONT_CUT = 1'b1
) (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 pol_h_low,
    input  wire                 pol_v_low,
    input  wire                 mid_arm,
    input  wire [`Y_W:0]        mid_line,
    input  wire                 porch_load,
    input  wire [3:0]           h_back_i,
    input  wire [3:0]           h_front_i,
    input  wire [3:0]           v_back_i,
    input  wire [3:0]           v_front_i,
    output wire                 hsync,
    output wire                 vsync,
    output wire                 de,
    output wire [`X_W-1:0]      pix_x,
    output wire [`Y_W-1:0]      pix_y,
    output wire                 frame_end,
    output wire [7:0]           frame_id,
    output wire                 mid_fire,
    output wire [3:0]           h_back_o,
    output wire [3:0]           h_front_o,
    output wire [3:0]           v_back_o,
    output wire [3:0]           v_front_o
);
    wire [`X_W:0] h_count;
    wire [`Y_W:0] v_count;
    wire          h_wrap;
    wire          v_wrap;
    wire          core_rst_n;
    wire          hsync_n_unused;
    wire          vsync_n_unused;

    // Mid-fire can request a soft wipe of beam counters via rst_n AND.
    assign core_rst_n = rst_n & ~mid_fire;

    h_beam u_h (
        .clk     (clk),
        .rst_n   (core_rst_n),
        .h_count (h_count),
        .h_wrap  (h_wrap),
        .hsync_n (hsync_n_unused)
    );

    v_beam u_v (
        .clk     (clk),
        .rst_n   (core_rst_n),
        .h_wrap  (h_wrap),
        .v_count (v_count),
        .v_wrap  (v_wrap),
        .vsync_n (vsync_n_unused)
    );

    sync_form u_sf (
        .h_count   (h_count),
        .v_count   (v_count),
        .pol_h_low (pol_h_low),
        .pol_v_low (pol_v_low),
        .hsync     (hsync),
        .vsync     (vsync)
    );

    wire            de_raw;
    wire            de_candidate;
    wire            h_front_seg;
    wire            v_active_span;
    wire            front_in;
    wire            de_front;
    wire            de_spill;
    wire            frame_kill_unused;
    wire [`X_W-1:0] pix_x_raw;
    wire [`Y_W-1:0] pix_y_raw;
    wire            risk_latched_unused;

    // 行段顺序（与 timing_params.vh / h_beam 一致）：
    //   [0, H_SYNC) 同步；[H_SYNC, H_SYNC+H_BACK) 后肩；
    //   [H_WIN0, H_WIN0+H_ACTIVE) 严格有效；[H_FRONT0, H_TOTAL) 前肩。
    // 窗口起点 H_WIN0 钉在后肩尾，前肩归类绝不移动它。
    localparam integer H_WIN0 = `H_SYNC_W + `H_BACK_W;
    localparam integer H_FRONT0 = H_WIN0 + `H_ACTIVE_W;
    localparam integer V_WIN0 = `V_SYNC_W + `V_BACK_W;

    active_window u_aw (
        .h_count (h_count),
        .v_count (v_count),
        .de      (de_raw),
        .pix_x   (pix_x_raw),
        .pix_y   (pix_y_raw)
    );

    // 前肩段解码：行计数落在前肩区间，且该行处于场有效纵窗内
    // （前肩候选标记只在有效行上携带，与软件 frame_pixels_row_front 同构）。
    assign h_front_seg   = (h_count >= H_FRONT0) && (h_count < `H_TOTAL);
    assign v_active_span = (v_count >= V_WIN0) && (v_count < (V_WIN0 + `V_ACTIVE_W));
    assign front_in      = h_front_seg & v_active_span;

    // 进入前肩裁决前的原始标记：严格有效窗 de_raw，加上前肩段上的候选有效标记。
    assign de_candidate  = de_raw | front_in;

    // 前肩归类钩子：FRONT_CUT=1 即灭（前肩标记置无效）；FRONT_CUT=0 仍算有效。
    // 默认 FRONT_CUT=1 时 de_front 与历史 de_raw 逐拍相同，既有激励不受影响。
    front_class u_fc (
        .de_raw  (de_candidate),
        .in_front(front_in),
        .mode_cut(FRONT_CUT),
        .de_adj  (de_front)
    );

    spill_guard u_sg (
        .de_in        (de_front),
        .sync_overlap (1'b0),
        .mode_forbid  (1'b0),
        .de_out       (de_spill),
        .frame_kill   (frame_kill_unused)
    );

    origin_pick u_op (
        .pix_x_raw  (pix_x_raw),
        .pix_y_raw  (pix_y_raw),
        .in_active  (de_spill),
        .mode_window(1'b1),
        .pix_x      (pix_x),
        .pix_y      (pix_y)
    );

    assign de = de_spill & ~frame_kill_unused;

    mid_event u_mid (
        .clk        (clk),
        .rst_n      (rst_n),
        .arm        (mid_arm),
        .fire_line  (mid_line),
        .v_count    (v_count),
        .h_wrap     (h_wrap),
        .fire_pulse (mid_fire)
    );

    latch_audit u_la (
        .clk          (clk),
        .rst_n        (rst_n),
        .suspect      (1'b0),
        .risk_latched (risk_latched_unused)
    );

    frame_stamp u_fs (
        .clk       (clk),
        .rst_n     (rst_n),
        .frame_end (frame_end),
        .frame_id  (frame_id)
    );

    porch_book u_pb (
        .clk       (clk),
        .rst_n     (rst_n),
        .load_en   (porch_load),
        .h_back_i  (h_back_i),
        .h_front_i (h_front_i),
        .v_back_i  (v_back_i),
        .v_front_i (v_front_i),
        .h_back_o  (h_back_o),
        .h_front_o (h_front_o),
        .v_back_o  (v_back_o),
        .v_front_o (v_front_o)
    );

    assign frame_end = v_wrap;
endmodule
