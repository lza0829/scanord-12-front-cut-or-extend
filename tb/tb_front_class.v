`timescale 1ns/1ps
`include "timing_params.vh"

// 前肩归类验收激励：
// 1) front_class 叶子在 cut/extend × in_front × de_raw 全部 8 种组合下的真值表；
// 2) 两个 scan_core（默认 FRONT_CUT=1 即灭 / 参数 FRONT_CUT=0 仍算有效）并行跑，
//    逐拍核对：即灭核在前肩段不得有 de；扩展核前肩候选拍必须全亮；
//    两种核在后肩尾窗口起点（h_count=H_SYNC+H_BACK）的有效拍都必须为高——
//    后肩一侧旧规矩不随前肩归类改变。
module tb_front_class;
    reg clk = 0;
    always #5 clk = ~clk;

    integer fail;

    // ---- 1) 叶子真值表 ----
    reg de_raw;
    reg in_front;
    reg mode_cut;
    wire de_adj;

    front_class u_fc_leaf (
        .de_raw  (de_raw),
        .in_front(in_front),
        .mode_cut(mode_cut),
        .de_adj  (de_adj)
    );

    task check_one;
        input integer cut;
        input integer front;
        input integer raw;
        input integer want;
        begin
            mode_cut  = cut[0];
            in_front  = front[0];
            de_raw    = raw[0];
            #1;
            if (de_adj !== want[0]) begin
                $display("FRONT_RTL_FAIL leaf cut=%0d front=%0d raw=%0d adj=%0b expect=%0b",
                         cut, front, raw, de_adj, want[0]);
                fail = 1;
            end
        end
    endtask

    integer cm, fr, rw, expv;

    // ---- 2) 双 scan_core 端到端 ----
    reg rst_n;

    wire hsync_c, vsync_c, de_cut, frame_end_c, mid_fire_c;
    wire hsync_e, vsync_e, de_ext, frame_end_e, mid_fire_e;
    wire [`X_W-1:0] x_c, x_e;
    wire [`Y_W-1:0] y_c, y_e;
    wire [7:0] fid_c, fid_e;
    wire [3:0] hbo_c, hfo_c, vbo_c, vfo_c;
    wire [3:0] hbo_e, hfo_e, vbo_e, vfo_e;

    scan_core dut_cut (
        .clk(clk), .rst_n(rst_n),
        .pol_h_low(1'b1), .pol_v_low(1'b1),
        .mid_arm(1'b0), .mid_line(5'd0),
        .porch_load(1'b0),
        .h_back_i(4'd0), .h_front_i(4'd0), .v_back_i(4'd0), .v_front_i(4'd0),
        .hsync(hsync_c), .vsync(vsync_c), .de(de_cut),
        .pix_x(x_c), .pix_y(y_c),
        .frame_end(frame_end_c), .frame_id(fid_c), .mid_fire(mid_fire_c),
        .h_back_o(hbo_c), .h_front_o(hfo_c), .v_back_o(vbo_c), .v_front_o(vfo_c)
    );

    scan_core #(.FRONT_CUT(1'b0)) dut_ext (
        .clk(clk), .rst_n(rst_n),
        .pol_h_low(1'b1), .pol_v_low(1'b1),
        .mid_arm(1'b0), .mid_line(5'd0),
        .porch_load(1'b0),
        .h_back_i(4'd0), .h_front_i(4'd0), .v_back_i(4'd0), .v_front_i(4'd0),
        .hsync(hsync_e), .vsync(vsync_e), .de(de_ext),
        .pix_x(x_e), .pix_y(y_e),
        .frame_end(frame_end_e), .frame_id(fid_e), .mid_fire(mid_fire_e),
        .h_back_o(hbo_e), .h_front_o(hfo_e), .v_back_o(vbo_e), .v_front_o(vfo_e)
    );

    localparam integer H_WIN0 = `H_SYNC_W + `H_BACK_W;
    localparam integer H_FRONT0 = H_WIN0 + `H_ACTIVE_W;
    localparam integer V_WIN0 = `V_SYNC_W + `V_BACK_W;

    integer k;
    integer hc, vc;
    integer in_vact, in_hfront, in_hactive, at_start;
    integer front_cycles;
    integer cut_front_hits, ext_front_hits;
    integer active_cycles, cut_active_hits, ext_active_hits;
    integer start_cut_seen, start_ext_seen;

    initial begin
        fail = 0;

        // 真值表：de_adj = de_raw & ~(in_front & mode_cut)
        for (cm = 0; cm < 2; cm = cm + 1) begin
            for (fr = 0; fr < 2; fr = fr + 1) begin
                for (rw = 0; rw < 2; rw = rw + 1) begin
                    expv = rw & ~(fr & cm);
                    check_one(cm, fr, rw, expv);
                end
            end
        end

        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;

        front_cycles = 0;
        cut_front_hits = 0;
        ext_front_hits = 0;
        active_cycles = 0;
        cut_active_hits = 0;
        ext_active_hits = 0;
        start_cut_seen = 0;
        start_ext_seen = 0;

        // 约 9 帧（H_TOTAL*V_TOTAL=325 拍/帧），留足覆盖。
        for (k = 0; k < 3000; k = k + 1) begin
            @(posedge clk);
            #1;  // 等 NBA 计数器更新与组合归类稳定
            hc = dut_cut.h_count;
            vc = dut_cut.v_count;
            in_vact    = (vc >= V_WIN0) && (vc < (V_WIN0 + `V_ACTIVE_W));
            in_hfront  = (hc >= H_FRONT0) && (hc < `H_TOTAL);
            in_hactive  = (hc >= H_WIN0) && (hc < (H_WIN0 + `H_ACTIVE_W));
            at_start   = (hc == H_WIN0);

            if (in_vact && in_hfront) begin
                front_cycles = front_cycles + 1;
                if (de_cut)  cut_front_hits = cut_front_hits + 1;
                if (de_ext) ext_front_hits = ext_front_hits + 1;
            end
            if (in_vact && in_hactive) begin
                active_cycles = active_cycles + 1;
                if (de_cut)  cut_active_hits = cut_active_hits + 1;
                if (de_ext) ext_active_hits = ext_active_hits + 1;
            end
            if (in_vact && at_start) begin
                if (de_cut) start_cut_seen = start_cut_seen + 1;
                if (de_ext) start_ext_seen = start_ext_seen + 1;
            end
        end

        $display("FRONT_RTL_MON front_cycles=%0d cut_front_hits=%0d ext_front_hits=%0d",
                 front_cycles, cut_front_hits, ext_front_hits);
        $display("FRONT_RTL_MON active_cycles=%0d cut_active=%0d ext_active=%0d start_cut=%0d start_ext=%0d",
                 active_cycles, cut_active_hits, ext_active_hits, start_cut_seen, start_ext_seen);

        if (front_cycles < (`H_FRONT_W * `V_ACTIVE_W * 2)) begin
            $display("FRONT_RTL_FAIL too_few_front_cycles=%0d", front_cycles);
            fail = 1;
        end
        if (cut_front_hits != 0) begin
            $display("FRONT_RTL_FAIL cut_mode_kept_front de=%0d", cut_front_hits);
            fail = 1;
        end
        if (ext_front_hits != front_cycles) begin
            $display("FRONT_RTL_FAIL extend_mode_lost_front ext=%0d/%0d", ext_front_hits, front_cycles);
            fail = 1;
        end
        if (cut_active_hits != active_cycles || ext_active_hits != active_cycles) begin
            $display("FRONT_RTL_FAIL active_window_changed cut=%0d ext=%0d active=%0d",
                     cut_active_hits, ext_active_hits, active_cycles);
            fail = 1;
        end
        if (start_cut_seen < 2 || start_ext_seen < 2) begin
            $display("FRONT_RTL_FAIL back_side_window_start cut=%0d ext=%0d",
                     start_cut_seen, start_ext_seen);
            fail = 1;
        end

        if (fail) begin
            $display("FRONT_RTL_FAIL");
            $finish;
        end
        $display("FRONT_RTL_PASS leaf_truth_table=ok cut_front_extinguished=1 extend_front_kept=1 back_start_fixed=1");
        $finish;
    end
endmodule
