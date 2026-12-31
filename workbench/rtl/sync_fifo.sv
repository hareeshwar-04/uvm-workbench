// ============================================================================
// Module      : sync_fifo
// File        : workbench/rtl/sync_fifo.sv
// Status      : FROZEN INTERFACE & TIMING CONTRACT (Stages 01-06)
//
// Parameters:
//   DATA_W    : Data payload width in bits (default 8).
//   DEPTH     : Number of entries; must be a power of 2 >= 2 (default 16).
//   ADDR_W    : $clog2(DEPTH) pointer width.
//   CNT_W     : $clog2(DEPTH) + 1 occupancy counter width (0..DEPTH).
//
// Reset Policy:
//   - Synchronous, active-low `rst_n` sampled on `posedge clk`.
//   - Clears `wr_ptr`, `rd_ptr`, `count`, `csr_rdata`, sticky error flags.
//   - Resets `csr_en` to 1'b1 (FIFO enabled out of reset) and `csr_watermark`
//     to DEPTH/2.
//
// Push / Pop Valid-Ready Handshake (FWFT, zero combinational loops):
//   - Push side : `push_ready` = `csr_en && !full`.
//                 NOTE: When `full`, `push_ready` stays 0 even if `pop_ready`
//                 is asserted on the same cycle (no combinational loop).
//                 A push commits on `posedge clk` iff
//                 `rst_n && push_valid && push_ready`.
//   - Pop side  : First-Word Fall-Through (FWFT).
//                 `pop_valid` = `csr_en && !empty`.
//                 `pop_data`  = `mem[rd_ptr]` (0-cycle read latency once the
//                 word has been written into `mem`).
//                 A pop commits on `posedge clk` iff
//                 `rst_n && pop_valid && pop_ready`.
//   - Simultaneous push + pop:
//       * Mid-depth (!full && !empty, csr_en=1): Both commit on `posedge clk`;
//         `wr_ptr` and `rd_ptr` advance; `count` is unchanged.
//       * When full  (count == DEPTH): Only pop commits; `count` -> DEPTH-1;
//         `push_ready` asserts on the following cycle.
//       * When empty (count == 0)    : Only push commits; `count` -> 1;
//         `pop_valid` asserts and `pop_data` drives the new word next cycle.
//
// CSR Register Map (active in Stage 06; tie csr_wr=0, csr_rd=0, csr_addr=0,
//                   csr_wdata=0 in Stages 01-05):
//   Synchronous 1-cycle read (`csr_rdata` updates on `posedge clk` on `csr_rd`).
//   Byte offsets (4-byte aligned, bits [3:0]):
//     0x0 CTRL      (RW, rst 0x0000_0001)
//                   [0]    en      (RW, rst 1)  : Enable push/pop handshakes.
//                   [1]    sw_clr  (W1P, reads 0): Flush pointers & count.
//                   [31:2] rsvd    (RO, 0)
//     0x4 STATUS    (RO/W1C, rst 0x0000_0002)
//                   [0]    full             (RO)
//                   [1]    empty            (RO, rst 1)
//                   [2]    almost_full      (RO, count >= watermark)
//                   [3]    overflow_sticky  (W1C, latched on push_valid & full)
//                   [4]    underflow_sticky (W1C, latched on pop_ready & empty)
//                   [15:8] count            (RO, zero-extended occupancy)
//     0x8 WATERMARK (RW, rst DEPTH/2)
//                   [CNT_W-1:0] watermark (RW)
//     0xC VERSION   (RO, rst 0x0001_0000)
//                   [31:16] major = 16'h0001, [15:0] minor = 16'h0000
// ============================================================================

module sync_fifo #(
  parameter int DATA_W = 8,
  parameter int DEPTH  = 16,
  parameter int ADDR_W = $clog2(DEPTH),
  parameter int CNT_W  = ADDR_W + 1
) (
  input  logic              clk,
  input  logic              rst_n,

  // Push interface (valid/ready)
  input  logic              push_valid,
  output logic              push_ready,
  input  logic [DATA_W-1:0] push_data,

  // Pop interface (FWFT valid/ready)
  output logic              pop_valid,
  input  logic              pop_ready,
  output logic [DATA_W-1:0] pop_data,

  // Status sidebands
  output logic              full,
  output logic              empty,
  output logic [CNT_W-1:0]  count,

  // CSR register port (idle in Stages 01-05, active in Stage 06 RAL)
  input  logic              csr_wr,
  input  logic              csr_rd,
  input  logic [3:0]        csr_addr,
  input  logic [31:0]       csr_wdata,
  output logic [31:0]       csr_rdata
);

  localparam logic [3:0] ADDR_CTRL      = 4'h0;
  localparam logic [3:0] ADDR_STATUS    = 4'h4;
  localparam logic [3:0] ADDR_WATERMARK = 4'h8;
  localparam logic [3:0] ADDR_VERSION   = 4'hC;
  localparam logic [CNT_W-1:0] RST_WM   = CNT_W'(DEPTH / 2);

  logic [DATA_W-1:0] mem [0:DEPTH-1];
  logic [ADDR_W-1:0] wr_ptr;
  logic [ADDR_W-1:0] rd_ptr;

  logic              csr_en;
  logic [CNT_W-1:0]  csr_watermark;
  logic              overflow_sticky;
  logic              underflow_sticky;

  logic              do_push;
  logic              do_pop;
  logic              sw_clr_pulse;
  logic              almost_full;

  assign full        = (count == CNT_W'(DEPTH));
  assign empty       = (count == '0);
  assign almost_full = (count >= csr_watermark);

  assign push_ready  = csr_en && !full;
  assign pop_valid   = csr_en && !empty;
  assign pop_data    = mem[rd_ptr];

  assign do_push      = push_valid && push_ready;
  assign do_pop       = pop_valid  && pop_ready;
  assign sw_clr_pulse = csr_wr && (csr_addr == ADDR_CTRL) && csr_wdata[1];

  // Datapath pointers, memory, and occupancy counter
  always_ff @(posedge clk) begin
    if (!rst_n || sw_clr_pulse) begin
      wr_ptr <= '0;
      rd_ptr <= '0;
      count  <= '0;
    end else begin
      if (do_push) begin
        mem[wr_ptr] <= push_data;
        wr_ptr      <= wr_ptr + ADDR_W'(1);
      end
      if (do_pop) begin
        rd_ptr <= rd_ptr + ADDR_W'(1);
      end
      unique case ({do_push, do_pop})
        2'b10:   count <= count + CNT_W'(1);
        2'b01:   count <= count - CNT_W'(1);
        default: count <= count;
      endcase
    end
  end

  // CSR registers and sticky error flags
  always_ff @(posedge clk) begin
    if (!rst_n) begin
      csr_en           <= 1'b1;
      csr_watermark    <= RST_WM;
      overflow_sticky  <= 1'b0;
      underflow_sticky <= 1'b0;
      csr_rdata        <= 32'h0;
    end else begin
      if (csr_wr) begin
        case (csr_addr)
          ADDR_CTRL:      csr_en <= csr_wdata[0];
          ADDR_WATERMARK: csr_watermark <= csr_wdata[CNT_W-1:0];
          default: ;
        endcase
      end

      // Sticky flags: set on attempted push while full / pop while empty; W1C clears
      if (csr_wr && (csr_addr == ADDR_STATUS) && csr_wdata[3]) begin
        overflow_sticky <= 1'b0;
      end else if (csr_en && push_valid && full) begin
        overflow_sticky <= 1'b1;
      end

      if (csr_wr && (csr_addr == ADDR_STATUS) && csr_wdata[4]) begin
        underflow_sticky <= 1'b0;
      end else if (csr_en && pop_ready && empty) begin
        underflow_sticky <= 1'b1;
      end

      if (csr_rd) begin
        case (csr_addr)
          ADDR_CTRL:      csr_rdata <= {31'h0, csr_en};
          ADDR_STATUS:    csr_rdata <= {16'h0, {{(8-CNT_W){1'b0}}, count}, 3'h0,
                                        underflow_sticky, overflow_sticky,
                                        almost_full, empty, full};
          ADDR_WATERMARK: csr_rdata <= {{(32-CNT_W){1'b0}}, csr_watermark};
          ADDR_VERSION:   csr_rdata <= 32'h0001_0000;
          default:        csr_rdata <= 32'h0;
        endcase
      end
    end
  end

endmodule
