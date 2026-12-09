`timescale 1ns/1ps
`include "timing_params.vh"

module tb_scan_core;
    reg clk;
    reg rst_n;
    wire hsync, vsync, de, frame_end, mid_fire;
    wire [`X_W-1:0] pix_x;
    wire [`Y_W-1:0] pix_y;
    wire [7:0] frame_id;
    wire [3:0] h_back_o, h_front_o, v_back_o, v_front_o;

    integer cycles, h_lows, v_lows, frames, fail;

    scan_core dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .pol_h_low (1'b1),
        .pol_v_low (1'b1),
        .mid_arm   (1'b0),
        .mid_line  (5'd0),
        .porch_load(1'b0),
        .h_back_i  (4'd0),
        .h_front_i (4'd0),
        .v_back_i  (4'd0),
        .v_front_i (4'd0),
        .hsync     (hsync),
        .vsync     (vsync),
        .de        (de),
        .pix_x     (pix_x),
        .pix_y     (pix_y),
        .frame_end (frame_end),
        .frame_id  (frame_id),
        .mid_fire  (mid_fire),
        .h_back_o  (h_back_o),
        .h_front_o (h_front_o),
        .v_back_o  (v_back_o),
        .v_front_o (v_front_o)
    );

    initial begin
        clk = 0;
        forever #5 clk = ~clk;
    end

    initial begin
        fail = 0;
        cycles = 0;
        h_lows = 0;
        v_lows = 0;
        frames = 0;
        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;

        repeat (`H_TOTAL * `V_TOTAL * 2 + 8) begin
            @(posedge clk);
            cycles = cycles + 1;
            if (!hsync) h_lows = h_lows + 1;
            if (!vsync) v_lows = v_lows + 1;
            if (frame_end) frames = frames + 1;
        end

        if (frames < 2) begin
            $display("TB_FAIL frames=%0d", frames);
            fail = 1;
        end
        if (h_lows < (`H_SYNC_W * `V_TOTAL)) begin
            $display("TB_FAIL h_lows=%0d", h_lows);
            fail = 1;
        end
        if (v_lows < (`V_SYNC_W * `H_TOTAL)) begin
            $display("TB_FAIL v_lows=%0d", v_lows);
            fail = 1;
        end
        if (frame_id < 8'd2) begin
            $display("TB_FAIL frame_id=%0d", frame_id);
            fail = 1;
        end

        if (fail) begin
            $display("TB_FAIL");
            $finish;
        end
        $display("TB_PASS frames=%0d h_lows=%0d v_lows=%0d frame_id=%0d", frames, h_lows, v_lows, frame_id);
        $finish;
    end
endmodule
