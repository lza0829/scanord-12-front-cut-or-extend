`timescale 1ns/1ps
`include "timing_params.vh"

module tb_mid_rst;
    reg clk;
    reg rst_n;
    reg mid_arm;
    wire hsync, vsync, de, frame_end, mid_fire;
    wire [`X_W-1:0] pix_x;
    wire [`Y_W-1:0] pix_y;
    wire [7:0] frame_id;
    wire [3:0] h_back_o, h_front_o, v_back_o, v_front_o;

    integer fires, fail;

    scan_core dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .pol_h_low (1'b1),
        .pol_v_low (1'b1),
        .mid_arm   (mid_arm),
        .mid_line  (5'd5),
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
        fires = 0;
        mid_arm = 0;
        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;
        @(posedge clk);
        mid_arm = 1;
        @(posedge clk);
        mid_arm = 0;

        repeat (`H_TOTAL * `V_TOTAL * 2) begin
            @(posedge clk);
            if (mid_fire) fires = fires + 1;
        end

        if (fires < 1) begin
            $display("MID_FAIL no_fire");
            fail = 1;
        end
        if (fail) begin
            $display("MID_FAIL");
            $finish;
        end
        $display("MID_PASS fires=%0d", fires);
        $finish;
    end
endmodule
