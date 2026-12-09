`timescale 1ns/1ps
`include "timing_params.vh"

module tb_porch_load;
    reg clk;
    reg rst_n;
    reg porch_load;
    wire hsync, vsync, de, frame_end, mid_fire;
    wire [`X_W-1:0] pix_x;
    wire [`Y_W-1:0] pix_y;
    wire [7:0] frame_id;
    wire [3:0] h_back_o, h_front_o, v_back_o, v_front_o;

    integer fail;

    scan_core dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .pol_h_low (1'b1),
        .pol_v_low (1'b1),
        .mid_arm   (1'b0),
        .mid_line  (5'd0),
        .porch_load(porch_load),
        .h_back_i  (4'd5),
        .h_front_i (4'd4),
        .v_back_i  (4'd3),
        .v_front_i (4'd2),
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
        porch_load = 0;
        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;
        @(posedge clk);
        if (h_back_o != 4'd3) begin
            $display("PORCH_FAIL default_back=%0d", h_back_o);
            fail = 1;
        end
        porch_load = 1;
        @(posedge clk);
        porch_load = 0;
        @(posedge clk);
        if (h_back_o != 4'd5 || h_front_o != 4'd4 || v_back_o != 4'd3 || v_front_o != 4'd2) begin
            $display("PORCH_FAIL loaded %0d %0d %0d %0d", h_back_o, h_front_o, v_back_o, v_front_o);
            fail = 1;
        end
        if (fail) begin
            $display("PORCH_FAIL");
            $finish;
        end
        $display("PORCH_PASS h_back=%0d h_front=%0d v_back=%0d v_front=%0d", h_back_o, h_front_o, v_back_o, v_front_o);
        $finish;
    end
endmodule
