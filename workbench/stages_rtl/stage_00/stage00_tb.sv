`include "uvm_macros.svh"
package stage00_pkg;
  import uvm_pkg::*;

  class expected_demoter extends uvm_report_catcher;
    `uvm_object_utils(expected_demoter)

    function new(string name = "expected_demoter");
      super.new(name);
    endfunction

    virtual function action_e catch();
      if (get_severity() == UVM_ERROR && get_id() == "NEG_TEST") begin
        set_severity(UVM_INFO);
        set_message({"[DEMOTED] ", get_message()});
      end
      return THROW;
    endfunction
  endclass

  class vis_test extends uvm_test;
    `uvm_component_utils(vis_test)

    function new(string name = "vis_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    task run_phase(uvm_phase phase);
      uvm_cmdline_processor clp = uvm_cmdline_processor::get_inst();
      expected_demoter catcher  = expected_demoter::type_id::create("catcher");
      string tag = "default";

      phase.raise_objection(this);
      void'(clp.get_arg_value("+RUN_TAG=", tag));

      `uvm_info("STAGE00", $sformatf("Run tag: %s", tag), UVM_LOW)
      `uvm_info("STAGE00", "Medium verbosity trace", UVM_MEDIUM)
      `uvm_info("STAGE00", "High verbosity trace", UVM_HIGH)

      uvm_report_cb::add(null, catcher);
      `uvm_error("NEG_TEST", "Simulated negative-test condition")
      `uvm_info("STAGE00", "Visibility checks complete", UVM_LOW)
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module tb_top;
  import uvm_pkg::*;
  import stage00_pkg::*;
  initial run_test("vis_test");
endmodule
