import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import paramiko
from dotenv import load_dotenv
import os
import sys
import logging
import time
import threading
import queue
import re
from datetime import datetime
from datetime import date
import csv
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.backends._backend_tk import NavigationToolbar2Tk
import subprocess
from pathlib import Path
from scipy.interpolate import griddata
import customtkinter
from PIL import Image, ImageTk
from scp import SCPClient

import timing_graph_gen

from power_toggle import PowerSwitch
import state

#TODO PERFORMANCE CHECKING
# import cProfile
# import pstats
# profiler = cProfile.Profile()
# profiler.enable()

dir_path = Path("./captureMode")
dir_path.mkdir(parents=True, exist_ok=True)

dir_path = Path("./generatedHeatmaps")
dir_path.mkdir(parents=True, exist_ok=True)

if getattr(sys, 'frozen', False):
    # Running in a PyInstaller bundle
    application_path = os.path.dirname(sys.executable)
else:
    # Running in a normal Python environment
    application_path = os.path.dirname(os.path.abspath(__file__))

dotenv_path = os.path.join(application_path, '.env')
load_dotenv(dotenv_path=dotenv_path)

is_fpga_running = False

#TODO PERFORMANCE
#last_tick = time.perf_counter()

class RadarFunctionality2(customtkinter.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent)
        self.command_list_label = None
        self.dash_w_label = None
        self.dash_w_entry = None
        self.dash_s_label = None
        self.dash_s_entry = None
        self.dash_e_label = None
        self.dash_e_entry = None
        self.dash_b_label = None
        self.dash_b_entry = None
        self.dash_g_label = None
        self.dash_g_entry = None
        self.dash_capital_S_label = None
        self.dash_capital_S_entry = None
        self.dash_capital_D_label = None
        self.dash_capital_D_entry = None
        self.az_label = None
        self.az_entry = None
        self.el_label = None
        self.el_entry = None
        self.x_power_label = None
        self.x_power_entry = None
        self.y_power_label = None
        self.y_power_entry = None
        self.status_label = None
        self.status_entry = None
        self.fpga_command_string = None

        self.timestamp = None
        self.current_radar = None

        self.current_photo = None

        self.radar_style = ttk.Style()
        self.radar_style.theme_use('clam')
        self.radar_style.layout(
            'text.Horizontal.TProgressbar',
            [
                ('Horizontal.Progressbar.trough', {
                    'children': [
                        ('Horizontal.Progressbar.pbar', {
                            'side': 'left',
                            'sticky': 'ns'
                        }),
                        ('Horizontal.Progressbar.label', {
                            'sticky': 'nswe'
                        })
                    ],
                    'sticky': 'nswe'
                })
            ]
        )
        self.radar_style.configure(
            'text.Horizontal.TProgressbar',
            anchor='center',
            foreground='black'
        )

        self.dash_w_var = tk.DoubleVar()
        self.dash_s_var = tk.DoubleVar()
        self.dash_e_var = tk.DoubleVar()
        self.dash_b_var = tk.DoubleVar()
        self.dash_g_var = tk.DoubleVar()
        self.dash_capital_S_var = tk.IntVar()
        self.dash_eight_var = tk.IntVar()
        self.dash_nine_var = tk.IntVar()
        self.dash_capital_D_var = tk.IntVar()
        self.dash_y_var = tk.DoubleVar()
        self.dash_capital_V_var = tk.DoubleVar()
        self.dash_capital_C_var = tk.DoubleVar()

        self.columnconfigure(0, weight=10)
        self.columnconfigure(1, weight=10)
        self.columnconfigure(2, weight=1)
        self.rowconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # INNER FRAMES
        self.fpga_control_frame = customtkinter.CTkFrame(self)
        self.fpga_control_frame.grid(row=0, column=2, sticky="nsew")
        self.fpga_control_frame.grid_columnconfigure(0, weight=1)
        self.fpga_control_frame.grid_rowconfigure(list(range(0, 15)), weight=1)
        # self.fpga_control_frame.grid_columnconfigure(1, weight=1)

        # self.radar_control_frame = customtkinter.CTkFrame(self)
        # self.radar_control_frame.grid(row=1, column=2, sticky="nsew")
        # self.radar_control_frame.grid_columnconfigure(0, weight=1)
        # self.radar_control_frame.grid_rowconfigure(list(range(0, 4)), weight=1)

        self.output_frame = customtkinter.CTkFrame(self)
        self.output_frame.grid(column=0, columnspan=2, row=0, rowspan=2, sticky="nsew")
        self.output_frame.grid_columnconfigure(list(range(0, 2)), weight=1)
        self.output_frame.grid_columnconfigure(3, weight=5)
        # self.output_frame.grid_columnconfigure(4, weight=1)
        # self.output_frame.grid_columnconfigure(1, weight=1)
        self.output_frame.rowconfigure(list(range(0, 19)), weight=1)
        #self.output_frame.grid_propagate(False)

        self.timing_image_frame = customtkinter.CTkFrame(self.output_frame)
        self.timing_image_frame.grid(column=3, row=0, rowspan=19, sticky="nsew")
        self.timing_image_frame.rowconfigure(list(range(0,19)), weight=1)
        self.timing_image_frame.grid_propagate(False)

        self.recalculate_timing_button = customtkinter.CTkButton(self.fpga_control_frame, text="Recalculate Timing", command = lambda: self.recalculate_timing())
        self.recalculate_timing_button.grid(column=0, row=10)
        self.recalculate_timing_button.configure(width=200, font=("Arial", 14))

        self.destroy_timing_graph_button = customtkinter.CTkButton(self.fpga_control_frame, text="Close Timing Graph",command = lambda: self.destroy_existing_timing_graph())
        self.destroy_timing_graph_button.grid(column=0, row=11)
        self.destroy_timing_graph_button.configure(width=200, font=("Arial", 14))

        self.toolbar_frame = customtkinter.CTkFrame(self.output_frame, height=20)
        self.toolbar_frame.grid_propagate(False)
        # self.network_state = "Wifi"


        # infrastructure
        self.fpga_run_label = customtkinter.CTkLabel(self.fpga_control_frame, text="FPGA", fg_color = "#2B2B2B", text_color = "#E5A93B")
        self.fpga_run_label.grid(column=0, row=0, sticky='ew')
        self.fpga_run_label.configure(font=("Arial", 14, "underline"))

        self.basic_fpga_button = customtkinter.CTkButton(self.fpga_control_frame, text="Basic Run",
                                                               command=lambda:self.start_threading(self.normal_fpga))
        self.basic_fpga_button.grid(row=1, column=0)
        self.basic_fpga_button.configure(width=200, font=("Arial", 14))

        self.image_manipulation_label = customtkinter.CTkLabel(self.fpga_control_frame, text="Visualize", fg_color = "#2B2B2B", text_color = "#E5A93B")
        self.image_manipulation_label.grid(column=0, row=5, sticky='ew')
        self.image_manipulation_label.configure(font=("Arial", 14, "underline"))

        # self.run_heatmap_fpga_button = customtkinter.CTkButton(self.fpga_control_frame, text="Collect Heatmap Data",
        #                                                        command=lambda: self.start_threading(self.heat_map_fpga))
        self.run_heatmap_fpga_button = customtkinter.CTkButton(self.fpga_control_frame, text="Collect Heatmap Data",
                                                               command=lambda:self.start_heatmap_fpga_and_csv_threads())
        self.run_heatmap_fpga_button.grid(row=2, column=0)
        self.run_heatmap_fpga_button.configure(width=200, font=("Arial", 14))
        #
        # self.run_capture_fpga_button= tk.Button(self.fpga_control_frame, text="Capture FPGA", command=lambda:self.capture_fpga())
        # self.run_capture_fpga_button.grid(row=1, column=2)
        # self.run_capture_fpga_button.config(width=20, font=("Arial", 20))

        # Dont need a stop button because the runs with self terminate
        self.abort_fpga_button = customtkinter.CTkButton(self.fpga_control_frame, text="Abort FPGA",
                                                         command=lambda: self.start_threading(self.kill_fpga))
        self.abort_fpga_button.grid(column=0, row=4)
        self.abort_fpga_button.configure(width=200, font=("Arial", 14))

        self.create_heatmap_button = customtkinter.CTkButton(self.fpga_control_frame, text="Draw Heatmap",
                                                             command=lambda: self.create_heatmap())
        self.create_heatmap_button.grid(column=0, row=6)
        self.create_heatmap_button.configure(width=200, font=("Arial", 14))

        self.capture_packets_button = customtkinter.CTkButton(self.fpga_control_frame, text="Capture Raw Packets",
                                                              command=lambda: self.start_threading(
                                                                  self.capture_packets_run))
        self.capture_packets_button.grid(column=0, row=3)
        self.capture_packets_button.configure(width=200, font=("Arial", 14))

        self.power_switch = PowerSwitch(self.fpga_control_frame, label_a="X-Power", label_b="Y-Power")
        self.power_switch.grid(column=0, row=8)

        self.image_viewer_button = customtkinter.CTkButton(self.fpga_control_frame, text="Image Viewer", command=lambda: self.image_viewer())
        self.image_viewer_button.grid(column=0, row=7)
        self.image_viewer_button.configure(width=200, font=("Arial", 14))


        self.pulse_control_defaults = ["Default", "Balloon", "Kickback", "Radar Checkout"]
        self.pulse_control_combo_drop = customtkinter.CTkComboBox(self.fpga_control_frame, values=self.pulse_control_defaults, state="readonly",
                                                    command=self.set_initial_pulse_values)
        self.pulse_control_combo_drop.set(self.pulse_control_defaults[0])
        self.pulse_control_combo_drop.grid(column=0, row=9)
        self.pulse_control_combo_drop.configure(width=200, font=("Arial", 20), dropdown_font=("Arial", 20), justify="center")


        self.close_heatmap_button = None

        self.canvas = None
        self.timing_canvas = None
        self.progress_bar = None
        self.progress_bar_stage = 0
        self.CURRENT_FPGA_PID = None

        # self.power_queue = queue.Queue()
        self.latest_values = None
        # self.values_lock = threading.Lock()

        self.csv_queue = queue.Queue()
        self.raw_csv_queue = queue.Queue()
        self.fpga_queue = queue.Queue()
        #
        # self.csv_file = None
        # self.csv_writer = None

        self.initial_output_frame()

#TODO PERFORMANCE
    #     self.check_lag()
    # def check_lag(self):
    #     global last_tick
    #     now = time.perf_counter()
    #     elapsed = now - last_tick
    #     if elapsed > 0.2:  # Flag any stall longer than 200ms
    #         print(f"GUI blocked for {elapsed:.2f} seconds!")
    #     last_tick = now
    #     self.after(50, self.check_lag)

    def create_ssh_client(self):
        client = paramiko.client.SSHClient()
        client.load_system_host_keys()
        client.set_missing_host_key_policy(paramiko.client.AutoAddPolicy())

        return client

    def csv_writer_worker(self, timestamp, radar_selected):
        filename = os.path.join(
            application_path,
            f"{radar_selected}_heatmap_{timestamp}.csv"
        )

        try:
            with open(
                    filename,
                    "w",
                    newline="",
                    encoding="utf-8",
                    buffering=1
            ) as csv_file:
                csv_writer = csv.writer(csv_file)

                csv_writer.writerow([
                    "Azimuth",
                    "Elevation",
                    "X Power",
                    "Y Power"
                ])
                csv_file.flush()

                while True:
                    item = self.csv_queue.get()

                    try:
                        if item is None:
                            break

                        csv_writer.writerow(item)
                        csv_file.flush()

                    finally:
                        self.csv_queue.task_done()

        except Exception as e:
            print(f"CSV writer error: {e}")
            raise

    def raw_csv_writer_worker(self, timestamp, radar_selected):
        # timestamp = datetime.now().strftime("%m%d_%H%M%S")

        filename = os.path.join(
            application_path,
            f"{radar_selected}_RAW_OUTPUT_{timestamp}.csv"
        )
        with open(
                filename,
                'w',
                newline='',
                encoding='utf-8',
        ) as f:
            writer = csv.writer(f)
            writer.writerow(['raw_data'])

            while True:
                data = self.raw_csv_queue.get()
                try:
                    if data is None:
                        break
                    writer.writerow([data])
                finally:
                    self.raw_csv_queue.task_done()

    # def close_values_csv(self):
    #     if self.csv_file is not None:
    #         self.csv_file.close()
    #     self.csv_file = None
    #     self.csv_writer = None

    def initial_output_frame(self):
        self.az_var = tk.StringVar(value="0")
        self.el_var = tk.StringVar(value="0")
        self.x_power_var = tk.StringVar(value="0")
        self.y_power_var = tk.StringVar(value="0")
        self.status_var = tk.StringVar(value="Not Running")

        self.setup_initial_input_outputs()

        self.status_label = customtkinter.CTkLabel(self.output_frame, text="Status:", justify="center")
        self.status_label.grid(column=0, row=0, sticky="e", pady=10, padx=20)
        self.status_label.configure(font=("Arial", 14))
        self.status_entry = customtkinter.CTkEntry(self.output_frame, width = 200, textvariable=self.status_var, justify="center")
        self.status_entry.grid(column=1, row=0, pady=10, sticky="w")
        self.status_entry.configure(font=("Arial", 14))

    def start_heatmap_fpga_and_csv_threads(self):
        code = self.start_threading(self.heat_map_fpga)
        if code != 1:
            self.update_textboxes()
            self.start_csv_files_thread()



    def start_csv_files_thread(self):
        self.timestamp = datetime.now().strftime("%m%d_%H%M%S")
        self.current_radar_key = state.radar_choice.get()

        self.csv_thread = threading.Thread(
            target=self.csv_writer_worker,
            args=(self.timestamp, self.current_radar_key),
            daemon=True
        )
        self.raw_csv_thread = threading.Thread(
            target=self.raw_csv_writer_worker,
            args=(self.timestamp,self.current_radar_key),
            daemon=True
        )

        self.csv_thread.start()
        self.raw_csv_thread.start()

    def heat_map_fpga(self):
        if_run_failure = False

        print(f"Starting FPGA RUN {self.timestamp}")
        self.current_radar_key = state.radar_choice.get()

        # self.timestamp = datetime.now().strftime("%m%d_%H%M%S")
        # self.csv_thread = threading.Thread(
        #     target=self.csv_writer_worker,
        #     args=(self.timestamp, self.current_radar_key),
        #     daemon=True
        # )
        # self.raw_csv_thread = threading.Thread(
        #     target=self.raw_csv_writer_worker,
        #     args=(self.timestamp,self.current_radar_key),
        #     daemon=True
        # )
        #
        # self.csv_thread.start()
        # self.raw_csv_thread.start()

        try:
            # azDelta = float(state.ending_azimuth_value.get()) - float(state.starting_azimuth_value)
            # elDelta = float(state.ending_el_value) - float(state.starting_el_value)
            # azDeegPerS = 360.0 / float(state.speed_value)
            # elDegPerStep = float(state.increment_value) * 2.0
            # #REMOVE the 2.0 from expected_Q_value calculation
            # expected_Q_Value = int((azDelta / azDeegPerS) * (elDelta / elDegPerStep) * self.dash_capital_S_var.get() * 1.2)
            # state.expected_Q_VALUE_VALUE = expected_Q_Value
            azDelta = float(state.global_positioner_values["ending_azimuth_value"].get()) - float(state.global_positioner_values["starting_azimuth_value"].get())
            elDelta = float(state.global_positioner_values["ending_el_value"].get()) - float(state.global_positioner_values["starting_el_value"].get())
            azDeegPerS = 360.0 / float(state.global_positioner_values["speed_value"].get())
            elDegPerStep = float(state.global_positioner_values["increment_value"].get()) * 2.0
            #REMOVE the 2.0 from expected_Q_value calculation
            expected_Q_Value = int((azDelta / azDeegPerS + 1) * (elDelta / elDegPerStep + 1) * self.dash_capital_S_var.get() * 1.2)
            state.expected_Q_VALUE_VALUE = expected_Q_Value

            print(f"Q VALUE CALCULATION DATA: {self.dash_capital_S_var.get(),azDelta, elDelta, azDeegPerS, elDegPerStep, expected_Q_Value}")
        except:
            self.status_var.set("Check Positioner Inputs")
            return 1
        print(f"EXPECTED Q VALUE: {state.expected_Q_VALUE_VALUE}")
        client, channel = self.fl_network_mode()
        # client, channel = self.alex_network_mode()
        # stdin, stdout, stderr = client.exec_command("ls")
        # print(stdout.read().decode('utf-8'))

        # HIDE INPUT / OUTPUTS
        self.hide_initial_i_o()
        self.create_heatmap_button.grid_remove()
        self.display_fpga_output()
        self.display_chosen_command_list(f"-Q {state.expected_Q_VALUE_VALUE}")

        self.status_var.set("Starting FPGA")
        self.status_entry.configure(fg_color="green", text_color = "black")



        print("After connection to fl network")
        global is_fpga_running
        is_fpga_running = True
        time.sleep(.2)
        self.progress_bar_label = customtkinter.CTkLabel(self.output_frame, text="Progress: ", justify="center")
        self.progress_bar_label.grid(column=0, row=7, sticky="e", padx=20)
        self.progress_bar = ttk.Progressbar(self.output_frame, orient="horizontal", mode="determinate",
                                            style="text.Horizontal.TProgressbar", length=400, value = 0,
                                            maximum=state.expected_Q_VALUE_VALUE)
        self.progress_bar.grid(column=1, row=7, sticky="w")

        try:
            channel.send(f"cd {os.environ['FPGAPATH']}\n")
            print(f"sent: cd {os.environ['FPGAPATH']}")
            time.sleep(.2)
            # 10/2
            channel.send(
                f"""./fpgaStream -w {self.dash_w_var.get()} -s {self.dash_s_var.get()} -e {self.dash_e_var.get()} -b {self.dash_b_var.get()} -g {self.dash_g_var.get()} -S {self.dash_capital_S_var.get()} -Q {state.expected_Q_VALUE_VALUE} -8 {int(self.dash_eight_var.get())} -9 {int(self.dash_nine_var.get())} -X -D {self.dash_capital_D_var.get()} -y {self.dash_y_var.get()} -V {self.dash_capital_V_var.get()} -C {self.dash_capital_C_var.get()} -u\n""")
            time.sleep(.2)
            print(f"FPGA RUNNING STATE: {is_fpga_running}")
            stdin, stdout,stderr = client.exec_command("pgrep -n fpgaStream")
            self.CURRENT_FPGA_PID = stdout.read().decode('utf-8').strip()
            print(self.CURRENT_FPGA_PID)


        except:
            pass
        buffer = ""

        # regex accounts for zeros
        position_pattern = re.compile(
            r"position:\s*(?P<az>[+-]?\d+(?:\.\d+)?)\s+azimuth,\s*"
            r"[+-]?\d+(?:\.\d+)?,\s*plate,\s*"
            r"(?P<el>[+-]?\d+(?:\.\d+)?)\s+altitude"
        )

        # power_pattern = re.compile(
        #     r"X power:\s*(?P<xPow>[+-]?\d+\.\d+).*?"
        #     r"Y power:\s*(?P<yPow>[+-]?\d+\.\d+)"
        #     r"num:\s*(?P<num>\d+),"
        # )
        power_pattern = re.compile(
            r"X power:\s*(?P<xPow>[+-]?\d+\.\d+).*?"
            r"Y power:\s*(?P<yPow>[+-]?\d+\.\d+).*?"
            r"num:\s*(?P<num>\d+),"
        )

        failure_pattern = re.compile(
            r"failure", re.IGNORECASE
        )

        max_buffer_length = 0

        try:
            last_position = None

            self.after(0, lambda: [
                self.status_var.set("RUNNING"),
                self.run_heatmap_fpga_button.configure(state="disabled"),
                self.capture_packets_button.configure(state="disabled"),
                self.basic_fpga_button.configure(state="disabled")
            ])
            while channel.active and is_fpga_running:

                if channel.recv_ready():
                    data = channel.recv(1024).decode("iso-8859-1")
                    # TODO PRINT COMMAND TO VIEW DATA
                    #print(repr(data))

                    # PUTTING RAW DATA INTO RAW CSV
                    self.raw_csv_queue.put(data)
                    buffer += data

                    if len(buffer) > max_buffer_length:
                        max_buffer_length = len(buffer)
                        print(f"New max buffer size: {max_buffer_length:,} characters")

                    # print(repr(buffer))
                    captured_match = re.search(r"Captured\s+(\d+)\s+packets\.", buffer)
                    if captured_match:
                        captured_count = int(captured_match.group(1))
                        print(f"FPGA FINISHED: captured {captured_count} packets")
                        is_fpga_running = False
                        break

                    failure_match = failure_pattern.search(buffer)
                    if failure_match:
                        print("FPGA FAILURE")
                        print(data)
                        is_fpga_running = False
                        if_run_failure = True
                        break

                    while True:
                        position_match = position_pattern.search(buffer)
                        power_match = power_pattern.search(buffer)

                        if position_match is None and power_match is None:
                            break

                        if position_match is not None and (
                                power_match is None or position_match.start() < power_match.start()):
                            last_position = position_match

                            buffer = buffer[position_match.end():]
                            continue

                        if power_match is not None:
                            if last_position is not None:
                                az = float(last_position.group("az"))
                                el = float(last_position.group("el"))
                                x_power = float(power_match.group("xPow"))
                                y_power = float(power_match.group("yPow"))
                                num_value = int(power_match.group('num'))
                                # THIS WILL UPDATE PROGRESS BAR
                                # self.update_progressbar(num_value, expected_Q_Value)
                                #TODO PROGRESSBAR
                                try:
                                    self.update_progressbar(num_value,state.expected_Q_VALUE_VALUE)
                                except Exception as e:
                                    print(f"PROGRESS BAR UPDATE FAILED {e}")

                                self.latest_values = (az, el, x_power, y_power)
                                self.csv_queue.put((az, el, x_power, y_power))

                                last_position = None
                            buffer = buffer[power_match.end():]
                            continue
                elif channel.recv_stderr_ready():
                    print("FPGA FAILURE")
                    err = channel.recv_stderr(1024).decode("iso-8859-1")
                    print("STDERR:", err)
                elif channel.exit_status_ready():
                    print("Exit status:", channel.recv_exit_status())
                else:
                    time.sleep(0.005)


        except Exception as e:
            import traceback
            print(f"ERROR DURING FPGASTREAM PROCESSING FOR HEATMAP: {e}")
            traceback.print_exc()

        finally:
            is_fpga_running = False
            if channel is not None:
                try:
                    channel.send("^S\n")
                    channel.send("^C\n")
                    channel.send("\x03")
                    time.sleep(0.2)
                except Exception as e:
                    pass
            if client is not None:
                client.close()

            self.csv_queue.put(None)
            self.raw_csv_queue.put(None)

            if self.csv_thread is not None:
                self.csv_thread.join()
            if self.raw_csv_thread is not None:
                self.raw_csv_thread.join()

            print("RUN FINISHED - in FINALLY OF heat_map_fpga")
            if if_run_failure:
                self.status_var.set("FPGA FAILURE")
                self.status_entry.configure(fg_color="yellow", text_color="black")
            else:
                self.status_var.set("FINISHED")
                self.status_entry.configure(fg_color="white", text_color="black")
            self.progress_bar_stage = 0
            self.progress_bar.destroy()
            self.progress_bar_label.destroy()
            # print(f"Maximum buffer size: {max_buffer_length:,} characters")
            self.hide_fpga_output()
            self.replace_initial_i_o()
            self.create_heatmap_button.grid()
            self.capture_packets_button.configure(state="normal")
            self.run_heatmap_fpga_button.configure(state="normal")
            self.basic_fpga_button.configure(state="normal")
            self.remove_chosen_command_list()
            self.latest_values = None
            self.az_var.set("")
            self.el_var.set("")
            self.x_power_var.set("")
            self.y_power_var.set("")

    def capture_packets_run(self):
        self.current_radar_key = state.radar_choice.get()
        print("RADAR KEY:", self.current_radar_key)
        self.socat_address = "10.42.0.1"
        #192.168.69.197
        packet_run_date_time = datetime.now().strftime("%m%d_%H%M%S")
        fake_update_bar_value = 0
        capture_run_Q_VALUE = 10000
        self.hide_initial_i_o()
        self.capture_packets_button.configure(state="disabled")
        self.run_heatmap_fpga_button.configure(state="disabled")
        self.create_heatmap_button.configure(state="disabled")
        self.progress_bar_label = customtkinter.CTkLabel(self.output_frame, text="Progress: ", justify="center")
        self.progress_bar_label.grid(column=0, row=5, sticky="e", padx=20)

        self.progress_bar = ttk.Progressbar(self.output_frame, orient="horizontal", mode="determinate",
                                            #style="yellow.Horizontal.TProgressbar", length=400,
                                            style="text.Horizontal.TProgressbar", length=400, value=0,
                                            maximum=capture_run_Q_VALUE)
        self.progress_bar.grid(column=1, row=5, sticky="w",padx=50)
        self.progress_bar['value'] = 0
        #TODO SEE IF THIS EXECUTES CORRECTLY
        # self.command_list_label = customtkinter.CTkLabel(self.output_frame,
        #                                                  text=f"""Command String: -w {self.dash_w_var.get()} -s {self.dash_s_var.get()} -e {self.dash_e_var.get()} -b {self.dash_b_var.get()} -g {self.dash_g_var.get()}
        # -S {self.dash_capital_S_var.get()} -Q {capture_run_Q_VALUE} -8 {int(self.dash_eight_var.get())} -9 {int(self.dash_nine_var.get())}
        # -X -D {self.dash_capital_D_var.get()} -y {self.dash_y_var.get()} -V {self.dash_capital_V_var.get()} -C {self.dash_capital_C_var.get()} -u""")

        #TODO COMMAND LIST UPDATE TESTING
        # command_string_text = f"""Command String: \t-S {self.dash_capital_S_var.get()} \t-D {self.dash_capital_D_var.get()} \t-u -w {self.dash_w_var.get()} \t-s {self.dash_s_var.get()}
        #                         \t-e {self.dash_e_var.get()} \t-b {self.dash_b_var.get()} \t-g {self.dash_g_var.get()} \t-y {self.dash_y_var.get()} \t-V {self.dash_capital_V_var.get()}
        #                             \t-C {self.dash_capital_C_var.get()} \t-k 10000 \t-q -c \t-Q {capture_run_Q_VALUE} \t-n
        #                         \t| socat - tcp:{self.socat_address}:7777"""
        # self.command_list_label = customtkinter.CTkLabel(self.output_frame, text=command_string_text)
        # self.command_list_label.grid(column=0, columnspan=2, row=12)
        # self.command_list_label.configure(font=("Arial", 14), justify="center")



        global is_fpga_running
        is_fpga_running = True
        # Todo make sure this works correctly. No cues but based off of -Q 10000
        # socat_pid = self.start_socat()
        # if not socat_pid:
        #     print("SOCAT ISSUE, ERROR OCCURRED")
        #     self.capture_packets_button.configure(state="normal")
        #     self.run_heatmap_fpga_button.configure(state="normal")
        #     self.create_heatmap_button.configure(state="normal")
        #     self.create_heatmap_button.grid()
        #     self.status_var.set("SOCAT ERROR")
        #     self.status_entry.configure(fg_color="Yellow", text_color="black")
        #     self.progress_bar_stage = 0
        #     self.progress_bar_label.destroy()
        #     self.progress_bar.destroy()
        #     self.replace_initial_i_o()
        #     #self.command_list_label.grid_remove()
        #     return 0


        client, channel = self.fl_network_mode()
        print("After connection to fl network")
        time.sleep(.2)
        channel.send(f"cd {os.environ['FPGAPATH']}\n")
        print(f"sent: cd {os.environ['FPGAPATH']}")

        # CMD LINE 10/2
        #TODO NEED NEW COMMAND LAPTOP
        channel.send(
            #f"""./fpgaStream -w {self.dash_w_var.get()} -s {self.dash_s_var.get()} -e {self.dash_e_var.get()} -b {self.dash_b_var.get()} -g {self.dash_g_var.get()} -S {self.dash_capital_S_var.get()} -k 8000 -Q 10000 -q -c -y 6.25 -V {1 / self.dash_w_var.get()} -C 0.05 -u | socat - tcp:10.42.0.1:7777\n""")
        # EXAMPLE STREAM'./fpgaStream -S 300 -D 10 -u -w 0.96 -s 2.0 -e 2.0 -b 0.0 -g -1.0 -y 5.8 -V 6.3 -C 0.1 -k 8000 -q -Q 3000 -n'
        #     f'./fpgaStream -S {self.dash_capital_S_var.get()} -D {self.dash_capital_D_var.get()} -u -w {self.dash_w_var.get()} -s {self.dash_s_var.get()} -e {self.dash_e_var.get()} -b {self.dash_b_var.get()} -g {self.dash_g_var.get()} -y {self.dash_y_var.get()} -V {self.dash_capital_V_var.get()} -C {self.dash_capital_C_var.get()} -k 10000 -q -c -Q {capture_run_Q_VALUE} -n | socat - tcp:10.42.0.1:7777\n')
            f'./fpgaStream -S {self.dash_capital_S_var.get()} -D {self.dash_capital_D_var.get()} -u -w {self.dash_w_var.get()} -s {self.dash_s_var.get()} -e {self.dash_e_var.get()} -b {self.dash_b_var.get()} -g {self.dash_g_var.get()} -y {self.dash_y_var.get()} -V {self.dash_capital_V_var.get()} -C {self.dash_capital_C_var.get()} -k 10000 -q -Q {capture_run_Q_VALUE} -n\n')
        time.sleep(.1)

        self.display_chosen_command_list(f"-k 10000 -q -Q {capture_run_Q_VALUE} -n")

        num_pattern = re.compile(
            r"num:\s*(?P<num>\d+),\s*"
        )

        buffer = ''
        self.status_var.set("Capture Run Started")
        self.status_entry.configure(fg_color="green", text_color="white")
        try:
            while channel.active and is_fpga_running:
                if channel.recv_ready():
                    data = channel.recv(1024).decode("iso-8859-1")
                    fake_update_bar_value += 100
                    print(repr(data))
                    buffer += data
                    num_match = num_pattern.search(buffer)
                    self.update_progressbar(fake_update_bar_value, capture_run_Q_VALUE)

                    captured_match = re.search(r"Captured\s+(\d+)\s+packets\.", buffer)
                    if captured_match:
                        captured_count = int(captured_match.group(1))
                        print(f"FPGA FINISHED: captured {captured_count} packets")
                        is_fpga_running = False
                        break

                    if num_match:
                        num_value = int(num_match.group("num"))
                        self.update_progressbar(num_value, capture_run_Q_VALUE)
        except:
            print("EXCEPTION OCCURRED IN capture_packets_run")
            # self.kill_socat(socat_pid)
            socat_pid = None

        finally:
            self.radar_packet_file_consolidation(client, self.current_radar_key, packet_run_date_time)
            self.capture_packets_button.configure(state="normal")
            self.run_heatmap_fpga_button.configure(state="normal")
            self.create_heatmap_button.configure(state="normal")
            self.create_heatmap_button.grid()
            self.status_var.set("Capture Run Finished")
            self.status_entry.configure(fg_color="white", text_color="black")
            self.progress_bar_stage = 0
            self.progress_bar_label.destroy()
            self.progress_bar.destroy()
            self.replace_initial_i_o()
            #self.command_list_label.grid_remove()
            self.remove_chosen_command_list()
            #KILL SOCAT
            channel.close()
            client.close()
            # if socat_pid is not None:
            #     self.kill_socat(socat_pid)
            #self.rename_fpga_output(self.current_radar_key, packet_run_date_time)
            return None

    def update_progressbar(self, value, max_q_value):
        '''
        Updates the progress bar, update_idletasks forces a gui refresh so this might not be optimal but
        I won't know until testing. The other option would be to create a .after(x, update_progressbar) function
        INCLUDE MAx num for color change?
        '''
        self.progress_bar['value'] = value


        percentage = round(value/max_q_value*100)
        self.progress_bar.config(maximum = max_q_value, value=value)

        self.radar_style.configure(
            'text.Horizontal.TProgressbar',
            text=f'{percentage:.1f}%'
        )

        #self.progress_bar.configure(style="yellow.Horizontal.TProgressbar")


    def rename_fpga_output(self, selected_radar, timestamp):
        radar_path = Path(f"./captureMode/{selected_radar}")
        radar_path.mkdir(parents=True, exist_ok=True)

        result = subprocess.run(['mv', './captureMode/000', f"./captureMode/{selected_radar}/{timestamp}"], capture_output=True, text=True)
        print(result.stdout)
        print(result.stderr)

    def start_socat(self):
        #SET UP SOCAT ON LOCAL MACHINE
        print("SOCAT INSTANTIATION")
        socat_pid = None
        cwd = Path.cwd()

        try:
            #TODO
            #A ZOMBIE PROCESS IS CREATED IF SOCAT EXIT STATUS IS NOT READ, WITH THE CURRENT ABORT SEQUENCE
            target_directory = f"{cwd}/captureMode"
            # subprocess.run(['socat', 'tcp-l:7777,reuseaddr,fork', 'system:\'cpio -i\''], cwd=target_directory,
            #                check=True)
            subprocess.Popen(['socat', 'tcp-l:7777,reuseaddr,fork', 'system:\'cpio -i\''], cwd=target_directory)
        except subprocess.CalledProcessError as e:
            print(f"Command failed with exit code {e.returncode}")
            return False
        #GET SOCAT PID FOR CLEAN EXIT
        try:
            pid_check_result = subprocess.Popen(['pgrep', 'socat'], stdout=subprocess.PIPE, text=True)
            stdout, stderr = pid_check_result.communicate()
            socat_pid = stdout.strip()
        except subprocess.CalledProcessError as e:
            print(f"Command failed with exit code {e.returncode}")

        if socat_pid is not None and socat_pid != "":
            print(f"SOCAT PID:{socat_pid}")
            return socat_pid
        else:
            print("SOCAT INSTANTIATION FAILED")
            return False

    def radar_packet_file_consolidation(self, client, current_radar, timestamp):
        try:
            #channel.send(f"mkdir packet_run_{timestamp} && mv *.bin packet_run_{timestamp}\n")
            #time.sleep(0.1)
            #channel.send(f"tar -czf radar-8-{timestamp}.tgz daq005*.bin\n")
            #tar - czvf testTar.tgz / home / sq / sq / stormquant - beta / cmake - build - debug / common / fpga - hdl - driver / daq005 *.bin - -transform = 's#.*/##'
            #stdin, stdout, stderr = client.exec_command(f"tar -czf radar-8-{timestamp}.tgz /home/sq/sq/stormquant-beta/cmake-build-debug/common/fpga-hdl-driver/daq005*.bin --transform='s#.*/##'\n")
            stdin, stdout, stderr = client.exec_command(
                f"cd {os.environ['FPGAPATH']} && tar -czf /home/sq/{current_radar}-{timestamp}.tgz daq005*.bin && rm *.bin\n")
            print(stdout.channel.recv(1024))
            print(stderr.channel.recv(1024))
        except subprocess.CalledProcessError as e:
            print(f"Command failed with exit code {e.returncode}")


        try:
            with SCPClient(client.get_transport()) as scp:
                scp.get(f"/home/sq/{current_radar}-{timestamp}.tgz", "./generatedBinFiles/")
        except Exception as e:
            print(f"TGZ SCP FROM RADAR TO LAPTOP failed with exit code {e}")
        try:
            os.system(f"scp ./generatedBinFiles/radar-8-{timestamp}.tgz data:/home/alex/RCATT_BIN/.")
        except Exception as e:
            print(f"SCP TO DATA SERVER failed with exit code {e}")

    def kill_socat(self, pid):
        print(f"KILLING SOCAT {pid}")
        pid_kill_check = subprocess.Popen(['kill', f'{pid}'], stdout=subprocess.PIPE, text=True)
        stdout, stderr = pid_kill_check.communicate()
        print(f"CLOSE SOCAT STDOUT REPORT: {stdout}")
        print(f"CLOSE SOCAT STDERR REPORT: {stderr}")


    def kill_fpga(self):
        timestamp = time.time()
        print(f"{timestamp}: Killing FPGA")
        if self.az_label is not None:
            self.hide_fpga_output()
            self.create_heatmap_button.grid()
        if self.progress_bar is not None:
            self.progress_bar.destroy()
        if self.command_list_label is not None:
            self.command_list_label.grid_remove()
        self.replace_initial_i_o()
        global is_fpga_running
        is_fpga_running = False
        self.status_var.set("Running Abort")
        self.status_entry.configure(fg_color="orange")
        client = None

        try:
            client, channel = self.fl_network_mode()

            if self.CURRENT_FPGA_PID:
                stdin, stdout, stderr = client.exec_command(f"kill -9 {self.CURRENT_FPGA_PID}")
                print(f"STDOUT: {stdout.read().decode('utf-8')}")
                #print(f"STDERR: {stderr.read().decode('utf-8')}")
        except Exception as e:
            print(f"FPGA abort error: {e}")
        finally:
            if client is not None:
                client.close()
            self.status_var.set("Abort Finished")

            print("END OF ABORT FUNCTION")
            self.status_entry.configure(fg_color="white", text_color="black")

            self.progress_bar_stage = 0

    def start_threading(self, funct, *args):
        print(state.power_selected)
        # TODO THE FOLLOWING GETS THE RADAR SELECTED IN THE HEADER
        radar_choice = state.radar_choice.get()
        radar_dict = state.radars_found.get_dict()
        print(f"INSIDE START_THREADING {radar_dict[radar_choice]}")

        # check for fpga_heat_map vs abort and capture
        self.current_radar_key = state.radar_choice.get()
        for key, value in state.radars_found.get_dict().items():
            if key == self.current_radar_key:
                self.current_radar_value = value
        print(f"INSIDE START_THREADING {self.current_radar_value}")
        print(funct.__name__)
        if self.current_radar_value == "--------" or self.current_radar_value is None or self.current_radar_value == "Select A Radar":
            self.status_var.set("Please Select A Radar")
            self.status_entry.configure(fg_color="yellow", text_color="Black")
            return 1
        else:
            if funct.__name__ == "continuous_waveform" or funct.__name__ == "standard_60_waveform":
                thread = threading.Thread(
                    target=funct,
                    args=args,
                    daemon=True
                )
                thread.start()
            else:
                error_code = self.check_inputs(funct.__name__)
                if error_code == 0:
                    thread = threading.Thread(
                        target=funct,
                        args=args,
                        daemon=True
                    )
                    thread.start()
                else:
                    self.status_var.set("Check Inputs")
                    return 1

    # def alex_network_mode(self):
    #     self.curent_radar = self.radar_dict[self.radar_selected.get()]
    #     print(self.current_radar)
    #     try:
    #         client = self.create_ssh_client()
    #         client.connect(hostname=f"{self.current_radar}", username=f"{os.environ.get('CONNECTION_USERNAME')}",
    #                    password=f"{os.environ.get('CONNECTION_PASSWORD')}", look_for_keys=False, allow_agent=False)
    #         transport = client.get_transport()
    #         channel = transport.open_session()
    #         channel.get_pty()
    #         channel = client.invoke_shell()
    #         time.sleep(.1)
    #         logging.info("CONNECTED TO ALEX")
    #         return client, channel
    #     except:
    #         self.status_var.set("Network Error")
    #         self.status_entry.config(background="red")

    def fl_network_mode(self):
        self.current_radar_key = state.radar_choice.get()
        for key, value in state.radars_found.get_dict().items():
            if key == self.current_radar_key:
                self.current_radar_value = value
        print(f"INSIDE FLORIDA {self.current_radar_value}")
        self.status_var.set("Connecting to radar...")
        self.status_entry.configure(fg_color="yellow green", text_color="black")
        try:
            client = self.create_ssh_client()
            client.connect(hostname=f"{self.current_radar_value}", username=f"{os.environ.get('CONNECTION_USERNAME')}",
                           password=f"{os.environ.get('CONNECTION_PASSWORD')}", look_for_keys=False, allow_agent=False, timeout=10)
            # print(f"{self.positioner_selected_for_use} inside status")
            # print(f"{selected_positioner_global} GLOBAL status")
            transport = client.get_transport()
            channel = transport.open_session()
            channel.get_pty()
            channel = client.invoke_shell()
            time.sleep(.1)
            logging.info("CONNECTED TO FLORIDA NETWORK")
            return client, channel
        except:
            self.status_var.set("Network Error")
            self.status_entry.configure(fg_color="red", text_color="white")


    def update_textboxes(self):
        if self.latest_values is not None:
            # az, el, absAz, absEl, xPower, yPower = self.latest_values
            az, el, xPower, yPower = self.latest_values
            self.az_entry.delete(0, "end")
            self.az_entry.insert(0, az)

            self.el_entry.delete(0, "end")
            self.el_entry.insert(0, el)
            self.x_power_entry.delete(0, "end")
            self.x_power_entry.insert(0, xPower)
            self.y_power_entry.delete(0, "end")
            self.y_power_entry.insert(0, yPower)

            # self.az_var.set(f"{az}")
            # self.el_var.set(f"{el}")
            # self.x_power_var.set(f"{xPower}")
            # self.y_power_var.set(f"{yPower}")
        self.after(20, self.update_textboxes)
    def queue_update_textboxes(self):
        while True:
            queue_tuple = self.fpga_queue.get()
            if queue_tuple is None:
                break
            try:
                az, el, xPower, yPower = queue_tuple
                self.az_entry.delete(0, "end")
                self.az_entry.insert(0, az)
                self.el_entry.delete(0, "end")
                self.el_entry.insert(0, el)
                self.x_power_entry.delete(0, "end")
                self.x_power_entry.insert(0, xPower)
                self.y_power_entry.delete(0, "end")
                self.y_power_entry.insert(0, yPower)
                time.sleep(0.1)
            finally:
                self.fpga_queue.task_done()
    def fpga_thread(self):
        thread = threading.Thread(
            target=self.queue_update_textboxes,
            daemon=True
        )
        thread.start()

    def create_heatmap(self):
        '''
        Will Create a heatmap based on data accumulated by heat_map_fpga.
        Does not have protections against faulty data.
        calculation is currently based off of X POWER.
        :return:
        '''
        if self.timing_canvas is not None:
            self.timing_canvas.get_tk_widget().destroy()
        radar_for_title = None
        if self.az_label is not None:
            self.remove_output_network_widgets()
            self.heat_map_specific_hide()
        else:
            self.hide_initial_i_o()
            self.heat_map_specific_show()
        self.hide_initial_i_o()
        self.heat_map_specific_hide()
        self.status_label.grid_remove()
        self.status_entry.grid_remove()
        self.run_heatmap_fpga_button.configure(state="disabled")
        self.capture_packets_button.configure(state="disabled")
        self.basic_fpga_button.configure(state="disabled")
        azimuth_raw = []
        elevation_raw = []
        x_power_raw = []
        y_power_raw = []

        fig = None
        ax = None

        csv_file = filedialog.askopenfilename(
            initialdir=".",
            title="Choose a folder",
            filetypes=[
                ("csv files", "*.csv"),
                ("All Files", "*.*")
            ]
        )
        print(f"CHOSEN CSV{csv_file}")
        #TODO DOES NOT WORK IF THE FILE IS CHOSEN IN A DIFFERENT DIRECTORY
        if not csv_file:
            self.replace_initial_i_o()
            self.heat_map_specific_show()
            self.run_heatmap_fpga_button.configure(state="normal")
            self.capture_packets_button.configure(state="normal")
            self.basic_fpga_button.configure(state="normal")
            return

        with open(csv_file, "r", newline="") as file:
            reader = csv.reader(file)

            next(reader, None)
            for row in reader:
                if len(row) < 4:
                    continue
                try:
                    azimuth_raw.append(float(row[0]))
                    elevation_raw.append(float(row[1]))
                    x_power_raw.append(float(row[2]))
                    y_power_raw.append(float(row[3]))
                except ValueError:
                    continue
        if not azimuth_raw or not elevation_raw or not x_power_raw or not y_power_raw:
            self.status_var.set("Data error in CSV file")
            self.status_entry.configure(fg_color="Yellow", text_color="Black")
            print("VALID DATA MISSING")
            self.replace_initial_i_o()
            self.heat_map_specific_show()
            self.run_heatmap_fpga_button.configure(state="normal")
            self.capture_packets_button.configure(state="normal")
            self.basic_fpga_button.configure(state="normal")
            return
        azimuth = np.array(azimuth_raw)
        elevation = np.array(elevation_raw)

        try:
            if state.power_selected == "X-Power":
                #power_selected = np.array(x_power_raw)
                self.create_power_jpg(csv_file, azimuth, elevation, y_power_raw, 'Y-Power')
                fig, ax = self.create_power_jpg(csv_file, azimuth, elevation, x_power_raw, 'X-Power')
            else:
                #power_selected = np.array(y_power_raw)
                self.create_power_jpg(csv_file, azimuth, elevation, x_power_raw, 'X-Power')
                fig, ax = self.create_power_jpg(csv_file, azimuth, elevation, y_power_raw, 'Y-Power')
        except Exception as e:
            print(f"WITHIN CREATE HEATMAP: {e}")

        if fig is None or ax is None:
            self.status_var.set("Data error in CSV file")
            self.status_entry.configure(fg_color="Yellow", text_color="Black")
            print("VALID DATA MISSING")
            self.replace_initial_i_o()
            self.heat_map_specific_show()
            self.run_heatmap_fpga_button.configure(state="normal")
            self.capture_packets_button.configure(state="normal")
            self.basic_fpga_button.configure(state="normal")
            return 1

        # # NEW HEATMAP CREATION
        # try:
        #     fig, ax = plt.subplots(figsize=(8, 6))
        #     az_grid = np.linspace(azimuth.min(), azimuth.max(), 500)
        #     el_grid = np.linspace(elevation.min(), elevation.max(), 500)
        #
        #     AZ, EL = np.meshgrid(az_grid, el_grid)
        #
        #     POWER = griddata(
        #         (azimuth, elevation),
        #         power_selected,
        #         (AZ, EL),
        #         method="linear",
        #     )
        #
        #     peak_index = np.nanargmax(POWER)
        #
        #     peak_el, peak_az = np.unravel_index(
        #         peak_index,
        #         POWER.shape
        #     )
        #
        #     peak_azimuth = AZ[peak_el, peak_az]
        #     peak_elevation = EL[peak_el, peak_az]
        #     peak_power = POWER[peak_el, peak_az]
        #     ax.plot(
        #         peak_azimuth,
        #         peak_elevation,
        #         marker="x",
        #         markersize=12,
        #         markeredgewidth=3,
        #         color="black"
        #     )
        #
        #     ax.annotate(
        #         #f"{peak_azimuth:.2f}, {peak_elevation:.2f}",
        #         f"{peak_azimuth:.2f}, {peak_elevation:.2f}\n {peak_power:.2f} dB",
        #         (peak_azimuth, peak_elevation),
        #         xytext=(-20, -30),
        #         textcoords="offset points",
        #         color="black",
        #
        #     )
        #     heatmap = ax.pcolormesh(
        #         AZ,
        #         EL,
        #         POWER,
        #         shading="auto",
        #         cmap="inferno",
        #     )
        #
        #     # heatmap = ax.contour(
        #     #     AZ,
        #     #     EL,
        #     #     POWER,
        #     #     shading="auto",
        #     #     cmap="inferno"
        #     #     # cmap="gray
        #     # )
        #
        #     # plt.fig(4, 6)
        #
        #     #TITLE CHECK TO CONTAIN DATE INFO
        #     if "heatmap_" in csv_file:
        #         date_title = csv_file.split("_heatmap_")[1].split(".csv")[0]
        #         radar_for_title = os.path.basename(csv_file).split("_")[0]
        #         print(f" DATE_TITLE: {date_title} - {radar_for_title}")
        #         formatted_title = self.date_converter(date_title)
        #         print(f"FORMATTED_TITLE {formatted_title}")
        #         ax.set_title(f"{state.power_selected}: {radar_for_title.title()} {formatted_title}")
        #     else:
        #         ax.set_title(f"{state.power_selected} Heatmap")
        #
        #     fig.colorbar(heatmap, ax=ax, label=f"{state.power_selected} (dB)")
        #     ax.set_xlabel("Azimuth (degrees)")
        #     ax.set_ylabel("Elevation (degrees)")
        #
        #     plt.tight_layout()
        # except:
        #     self.replace_initial_i_o()
        #     self.heat_map_specific_show()
        #     self.run_heatmap_fpga_button.configure(state="normal")
        #     self.capture_packets_button.configure(state="normal")
        #     return
        #
        # # CREATE JPG IF IT DOESNT EXIT
        # csv_path = Path(csv_file)
        # if radar_for_title:
        #     radar_path = Path(f"./generatedHeatmaps/{radar_for_title}")
        #     radar_path.mkdir(parents=True, exist_ok=True)
        #
        #     output_dir = csv_path.parent / f"generatedHeatmaps/{radar_for_title}"
        #     current_heatmap_output = output_dir / (csv_path.stem + f"_{state.power_selected}"+ ".jpg")
        #     if not current_heatmap_output.exists():
        #         fig.savefig(
        #             current_heatmap_output,
        #             format="jpg",
        #             dpi=300,
        #             bbox_inches="tight"
        #         )
        # else:
        #     output_dir = csv_path.parent / "generatedHeatmaps/"
        #     current_heatmap_output = output_dir / (csv_path.stem + f"_{state.power_selected}" + ".jpg")
        #     if not current_heatmap_output.exists():
        #         fig.savefig(
        #             current_heatmap_output,
        #             format="jpg",
        #             dpi=300,
        #             bbox_inches="tight"
        #         )

        def fixed_width_coord(x,y):
            return f'x={x:8.2f}, y={y:8.2f}'
        ax.format_coord = fixed_width_coord
        ax.fmt_xdata = lambda x: f"{x:8.2f}"
        ax.fmt_ydata = lambda y: f"{y:8.2f}"
        self.output_frame.grid(columnspan=2)
        self.canvas = FigureCanvasTkAgg(fig, self.output_frame)
        self.canvas.draw()
        # self.canvas.get_tk_widget().grid(column=0, columnspan=2, row=0, rowspan=4, sticky="nsew")
        self.canvas.get_tk_widget().grid(column=0, row=0, columnspan=4, rowspan=4, sticky="nsew")
        # canvas.get_tk_widget().pack(side="top", fill="both", expand=True)
        self.toolbar_frame = customtkinter.CTkFrame(self.output_frame, width=100, height=40)

        self.recalculate_timing_button.configure(state="disabled")
        self.destroy_timing_graph_button.configure(state="disabled")



        self.toolbar = NavigationToolbar2Tk(self.canvas, self.toolbar_frame)
        self.toolbar.update()
        self.toolbar_frame.grid(column=0, row=4, sticky="sw")

        self.toolbar_frame.grid_propagate(False)

        #self.canvas.get_tk_widget().grid(column=0, columnspan=2, row=0, sticky="nsew")

        self.create_heatmap_button.configure(text="Close Heatmap", command=lambda: self.close_heatmap())

        # self.close_heatmap_button = customtkinter.CTkButton(self.fpga_control_frame, text="Close Heatmap",
        #                                                     command=lambda: self.close_heatmap())
        # self.close_heatmap_button.grid(column=0, row=2)
        # self.close_heatmap_button.configure(width=200, font=("Arial", 14))
        return self.canvas

    def create_power_jpg(self,csv_file, azimuth, elevation, power_selected, title):
        radar_for_title = None
        fig = None
        ax = None
        try:
            fig, ax = plt.subplots(figsize=(8, 6))
            az_grid = np.linspace(azimuth.min(), azimuth.max(), 500)
            el_grid = np.linspace(elevation.min(), elevation.max(), 500)

            AZ, EL = np.meshgrid(az_grid, el_grid)

            POWER = griddata(
                (azimuth, elevation),
                power_selected,
                (AZ, EL),
                method="linear",
            )

            peak_index = np.nanargmax(POWER)

            peak_el, peak_az = np.unravel_index(
                peak_index,
                POWER.shape
            )

            peak_azimuth = AZ[peak_el, peak_az]
            peak_elevation = EL[peak_el, peak_az]
            peak_power = POWER[peak_el, peak_az]
            ax.plot(
                peak_azimuth,
                peak_elevation,
                marker="x",
                markersize=12,
                markeredgewidth=3,
                color="black"
            )

            ax.annotate(
                # f"{peak_azimuth:.2f}, {peak_elevation:.2f}",
                f"{peak_azimuth:.2f}, {peak_elevation:.2f}\n {peak_power:.2f} dB",
                (peak_azimuth, peak_elevation),
                xytext=(-20, -30),
                textcoords="offset points",
                color="black",

            )
            heatmap = ax.pcolormesh(
                AZ,
                EL,
                POWER,
                shading="auto",
                cmap="inferno",
            )

            if "heatmap_" in csv_file:
                date_title = csv_file.split("_heatmap_")[1].split(".csv")[0]
                radar_for_title = os.path.basename(csv_file).split("_")[0]
                print(f" DATE_TITLE: {date_title} - {radar_for_title}")
                formatted_title = self.date_converter(date_title)
                print(f"FORMATTED_TITLE {formatted_title}")
                ax.set_title(f"{title}: {radar_for_title.title()} {formatted_title}")
            else:
                ax.set_title(f"{title} Heatmap")

            fig.colorbar(heatmap, ax=ax, label=f"{title} (dB)")
            ax.set_xlabel("Azimuth (degrees)")
            ax.set_ylabel("Elevation (degrees)")

            plt.tight_layout()
        except Exception as e:
            print(f"ERROR CREATING SECOND JPEG IN CREATE HEATMAP{e}")
            return False

        csv_path = Path(csv_file)
        if radar_for_title:
            radar_path = Path(f"./generatedHeatmaps/{radar_for_title}")
            radar_path.mkdir(parents=True, exist_ok=True)

            output_dir = csv_path.parent / f"generatedHeatmaps/{radar_for_title}"
            current_heatmap_output = output_dir / (csv_path.stem + f"_{title}" + ".jpg")
            if not current_heatmap_output.exists():
                fig.savefig(
                    current_heatmap_output,
                    format="jpg",
                    dpi=300,
                    bbox_inches="tight"
                )
        else:
            output_dir = csv_path.parent / "generatedHeatmaps/"
            current_heatmap_output = output_dir / (csv_path.stem + f"_{title}" + ".jpg")
            if not current_heatmap_output.exists():
                fig.savefig(
                    current_heatmap_output,
                    format="jpg",
                    dpi=300,
                    bbox_inches="tight"
                )

        return fig, ax

    def date_converter(self, date_of_data):
        # ex: 0116_123548
        current_year = str(date.today().year)
        print("INSIDE DATE CONVERTER")
        date_string = ""
        months = ["index zero","Jan", "Feb", "March", "April", "May", "June", "July", "August", "Sept", "Oct","Nov", "Dec"]
        date_array = date_of_data.split("_")
        month = int(date_array[0][0:2])
        date_string += f"{months[month]}"
        day = date_array[1][2:3]
        date_string += " " + day + " " + f"{current_year[2:]}" + " "
        for i, char in enumerate(date_array[1]):
            if i %2 ==0 and i != 0:
                date_string += ":"
            date_string += char
        return date_string

    def close_heatmap(self):
        if self.canvas is not None:
            self.output_frame.grid(columnspan=2)
            plt.close(self.canvas.figure)
            self.canvas.get_tk_widget().destroy()

            self.canvas = None
            # self.heatmap_fig = None
            # self.heatmap_ax = None
        if self.toolbar_frame is not None:
            self.toolbar_frame.grid_remove()

        # Remove close button
        # if self.close_heatmap_button is not None:
        #     self.close_heatmap_button.grid_remove()
        #     self.create_heatmap_button.grid()
        #
        #     self.close_heatmap_button = None
        self.create_heatmap_button.configure(text="Create Heatmap", command=lambda: self.create_heatmap())

        self.replace_initial_i_o()
        self.heat_map_specific_show()
        self.run_heatmap_fpga_button.configure(state="normal")
        self.capture_packets_button.configure(state="normal")
        self.status_var.set("Not Running")
        self.status_entry.configure(fg_color="white", text_color="black")

        # self.initial_output_frame()
        self.recalculate_timing_button.configure(state="normal")
        self.destroy_timing_graph_button.configure(state="normal")
        self.basic_fpga_button.configure(state="normal")

    def remove_output_network_widgets(self):
        self.az_entry.grid_remove()
        self.az_label.grid_remove()
        self.el_entry.grid_remove()
        self.el_label.grid_remove()
        self.x_power_entry.grid_remove()
        self.x_power_label.grid_remove()
        self.y_power_entry.grid_remove()
        self.y_power_label.grid_remove()
        #TODO JUST DID THIS
        # self.status_entry.grid_remove()
        # self.status_label.grid_remove()
        # self.dash_eight_entry.grid_remove()
        # self.dash_eight_label.grid_remove()
        # self.dash_nine_entry.grid_remove()
        # self.dash_nine_label.grid_remove()
        # self.create_heatmap_button.grid_remove()


    def replace_output_network_widgets(self):
        self.az_entry.grid()
        self.az_label.grid()
        self.el_entry.grid()
        self.el_label.grid()
        self.x_power_entry.grid()
        self.x_power_label.grid()
        self.y_power_entry.grid()
        self.y_power_label.grid()
        self.status_entry.grid()
        self.status_label.grid()
        self.dash_eight_entry.grid()
        self.dash_eight_label.grid()
        self.dash_nine_entry.grid()
        self.dash_nine_label.grid()
        #self.close_heatmap_button.grid_remove()
        #self.command_list_label.grid()


    def setup_initial_input_outputs(self):
        self.dash_w_label = customtkinter.CTkLabel(self.output_frame, text="w | Pulse width(ms):")
        self.dash_w_label.grid(column=0, row=4, sticky="e", padx=20)
        self.dash_w_label.configure(font=("Arial", 14))
        self.dash_w_entry = customtkinter.CTkEntry(self.output_frame, width=100, font=("Arial", 14), justify="center",
                                     textvariable=self.dash_w_var)
        self.dash_w_entry.grid(column=1, row=4, sticky="w")
        self.dash_w_var.set(0.96)

        self.dash_s_label = customtkinter.CTkLabel(self.output_frame, text="s | Pulse setup(ms):")
        self.dash_s_label.grid(column=0, row=5, sticky="e", padx=20)
        self.dash_s_label.configure(font=("Arial", 14))
        self.dash_s_entry = customtkinter.CTkEntry(self.output_frame, width=100, font=("Arial", 14), justify="center",
                                     textvariable=self.dash_s_var)
        self.dash_s_entry.grid(column=1, row=5, sticky="w")
        self.dash_s_var.set(2.0)

        self.dash_e_label = customtkinter.CTkLabel(self.output_frame, text="e | Pulse Holdover(ms):")
        self.dash_e_label.grid(column=0, row=6, sticky="e", padx=20)
        self.dash_e_label.configure(font=("Arial", 14))
        self.dash_e_entry = customtkinter.CTkEntry(self.output_frame, width=100, font=("Arial", 14), justify="center",
                                     textvariable=self.dash_e_var)
        self.dash_e_entry.grid(column=1, row=6, sticky="w")
        self.dash_e_var.set(2.0)

        self.dash_b_label = customtkinter.CTkLabel(self.output_frame, text="b | Rx Start:")
        self.dash_b_label.grid(column=0, row=7, sticky="e", padx=20)
        self.dash_b_label.configure(font=("Arial", 14))
        self.dash_b_entry = customtkinter.CTkEntry(self.output_frame,width=100, font=("Arial", 14), justify="center",
                                     textvariable=self.dash_b_var)
        self.dash_b_entry.grid(column=1, row=7, sticky="w")
        self.dash_b_var.set(0.0)

        self.dash_g_label = customtkinter.CTkLabel(self.output_frame, text="g | Rx stop:")
        self.dash_g_label.grid(column=0, row=8, sticky="e",padx=20)
        self.dash_g_label.configure(font=("Arial", 14))
        self.dash_g_entry = customtkinter.CTkEntry(self.output_frame, width=100,font=("Arial", 14), justify="center",
                                     textvariable=self.dash_g_var)
        self.dash_g_entry.grid(column=1, row=8, sticky="w")
        self.dash_g_var.set(-1.0)

        self.dash_capital_S_label = customtkinter.CTkLabel(self.output_frame, text="S | Pulse per s:")
        self.dash_capital_S_label.grid(column=0, row=9, sticky="e",padx=20)
        self.dash_capital_S_label.configure(font=("Arial", 14))
        self.dash_capital_S_entry = customtkinter.CTkEntry(self.output_frame, width=100,font=("Arial", 14), justify="center",
                                             textvariable=self.dash_capital_S_var)
        self.dash_capital_S_entry.grid(column=1, row=9, sticky="w")
        self.dash_capital_S_var.set(300)

        self.dash_capital_D_label = customtkinter.CTkLabel(self.output_frame, text="D | Read Before:")
        self.dash_capital_D_label.grid(column=0, row=10, sticky="e", padx=20)
        self.dash_capital_D_label.configure(font=("Arial", 14))
        self.dash_capital_D_entry = customtkinter.CTkEntry(self.output_frame, width=100,font=("Arial", 14), justify="center",
                                             textvariable=self.dash_capital_D_var)
        self.dash_capital_D_entry.grid(column=1, row=10, sticky="w")
        self.dash_capital_D_var.set(10)

        self.dash_eight_label = customtkinter.CTkLabel(self.output_frame, text="8 | Sample Start Offset:")
        self.dash_eight_label.grid(column=0, row=11, sticky="e", padx=20)
        self.dash_eight_label.configure(font=("Arial", 14))
        self.dash_eight_entry = customtkinter.CTkEntry(self.output_frame,width=100, font=("Arial", 14), justify="center",
                                         textvariable=self.dash_eight_var)
        self.dash_eight_entry.grid(column=1, row=11, sticky="w")
        self.dash_eight_var.set(0)

        self.dash_nine_label = customtkinter.CTkLabel(self.output_frame, text="9 | Sampling Length:")
        self.dash_nine_label.grid(column=0, row=12, sticky="e", padx=20)
        self.dash_nine_label.configure(font=("Arial", 14))
        self.dash_nine_entry = customtkinter.CTkEntry(self.output_frame,width=100, font=("Arial", 14), justify="center",
                                        textvariable=self.dash_nine_var)
        self.dash_nine_entry.grid(column=1, row=12, sticky="w")
        self.dash_nine_var.set(24)

        self.dash_y_label = customtkinter.CTkLabel(self.output_frame, text="y | FIR center frequency:")
        self.dash_y_label.grid(column=0, row=13, sticky="e", padx=20)
        self.dash_y_label.configure(font=("Arial", 14))
        self.dash_y_entry = customtkinter.CTkEntry(self.output_frame, width=100, font=("Arial", 14), justify="center", textvariable=self.dash_y_var)
        self.dash_y_entry.grid(column=1, row=13, sticky="w")
        self.dash_y_var.set(5.8)

        self.dash_capital_V_label = customtkinter.CTkLabel(self.output_frame, text="V | FIR Override:")
        self.dash_capital_V_label.grid(column=0, row=14, sticky="e", padx=20)
        self.dash_capital_V_label.configure(font=("Arial", 14))
        self.dash_capital_V_entry = customtkinter.CTkEntry(self.output_frame, width=100, font=("Arial", 14), justify="center",textvariable=self.dash_capital_V_var)
        self.dash_capital_V_entry.grid(column=1, row=14, sticky="w")
        self.dash_capital_V_var.set(6.3)

        self.dash_capital_C_label = customtkinter.CTkLabel(self.output_frame, text="C | FIR Parks width:")
        self.dash_capital_C_label.grid(column=0, row=15, sticky="e", padx=20)
        self.dash_capital_C_label.configure(font=("Arial", 14))
        self.dash_capital_C_entry = customtkinter.CTkEntry(self.output_frame, width=100, font=("Arial", 14), justify="center",textvariable=self.dash_capital_C_var)
        self.dash_capital_C_entry.grid(column=1, row=15, sticky="w")
        self.dash_capital_C_var.set(0.1)

        self.wave_form_label = customtkinter.CTkLabel(self.fpga_control_frame, text="Wave Form Commands", fg_color = "#2B2B2B", text_color = "#E5A93B")
        self.wave_form_label.grid(column=0, row=12, sticky='ew')
        self.wave_form_label.configure(font=("Arial", 14, "underline"))

        self.continuous_waveform_button = customtkinter.CTkButton(self.fpga_control_frame, width=10,
                                                                  text="Set Continuous Wave form",
                                                                  command=lambda: self.start_threading(
                                                                      self.continuous_waveform))
        self.continuous_waveform_button.grid(column=0, row=13)
        self.continuous_waveform_button.configure(width=200, font=("Arial", 14))

        self.standard_60_waveform_button = customtkinter.CTkButton(self.fpga_control_frame, width=10,
                                                                   text="Set 60 Wave form",
                                                                   command=lambda: self.start_threading(
                                                                       self.standard_60_waveform))
        self.standard_60_waveform_button.grid(column=0, row=14)
        self.standard_60_waveform_button.configure(width=200, font=("Arial", 14))

    def continuous_waveform(self):
        try:
            w_var = str(self.dash_w_var.get())
        except:
            input_warning = messagebox.showwarning("Warning", "Please enter valid Pulse Width")
            return 1

        client, channel = self.fl_network_mode()
        # client.exec_command(f"bash /home/sq/sq/stormquant-beta/scripts/siggen-program-cw-variable.sh {w_var}\n")
        stdin, stdout, stderr = client.exec_command(
            f"bash /home/sq/sq/stormquant-beta/scripts/siggen-program-cw-variable.sh {w_var}\n")
        print("STDOUT:")
        print(stdout.read().decode())
        print("STDERR:")
        print(stderr.read().decode())
        channel.close()
        client.close()
        self.continuous_waveform_button.configure(fg_color="green")
        self.standard_60_waveform_button.configure(fg_color="#1F6AA5")

    def standard_60_waveform(self):

        client, channel = self.fl_network_mode()
        stdin, stdout, stderr = client.exec_command(f"bash /home/sq/sq/stormquant-beta/scripts/siggen-program-60.sh\n")
        print("STDOUT:")
        print(stdout.read().decode())

        print("STDERR:")
        print(stderr.read().decode())
        channel.close()
        client.close()
        self.continuous_waveform_button.configure(fg_color="#1F6AA5")
        self.standard_60_waveform_button.configure(fg_color="green")

    def hide_initial_i_o(self):
        self.dash_w_label.grid_remove()
        self.dash_w_entry.grid_remove()
        self.dash_s_label.grid_remove()
        self.dash_s_entry.grid_remove()
        self.dash_e_label.grid_remove()
        self.dash_e_entry.grid_remove()
        self.dash_b_label.grid_remove()
        self.dash_b_entry.grid_remove()
        self.dash_g_label.grid_remove()
        self.dash_g_entry.grid_remove()
        self.dash_capital_S_label.grid_remove()
        self.dash_capital_S_entry.grid_remove()
        self.dash_capital_D_label.grid_remove()
        self.dash_capital_D_entry.grid_remove()
        self.dash_eight_label.grid_remove()
        self.dash_eight_entry.grid_remove()
        self.dash_nine_label.grid_remove()
        self.dash_nine_entry.grid_remove()
        self.dash_y_label.grid_remove()
        self.dash_y_entry.grid_remove()
        self.dash_capital_C_label.grid_remove()
        self.dash_capital_C_entry.grid_remove()
        self.dash_capital_V_label.grid_remove()
        self.dash_capital_V_entry.grid_remove()



    def heat_map_specific_hide(self):
        # TODO DOUBLE CHECK IF WORKING CORRECTLY
        self.abort_fpga_button.grid_remove()
        #self.create_heatmap_button.grid_remove()
        self.status_label.grid_remove()
        self.status_entry.grid_remove()

    def heat_map_specific_show(self):
        self.status_label.grid()
        self.status_entry.grid()
        self.abort_fpga_button.grid()
        #self.create_heatmap_button.grid()

    def replace_initial_i_o(self):
        self.dash_w_label.grid()
        self.dash_w_entry.grid()
        self.dash_s_label.grid()
        self.dash_s_entry.grid()
        self.dash_e_label.grid()
        self.dash_e_entry.grid()
        self.dash_b_label.grid()
        self.dash_b_entry.grid()
        self.dash_g_label.grid()
        self.dash_g_entry.grid()
        self.dash_capital_S_label.grid()
        self.dash_capital_S_entry.grid()
        self.dash_capital_D_label.grid()
        self.dash_capital_D_entry.grid()
        self.dash_eight_label.grid()
        self.dash_eight_entry.grid()
        self.dash_nine_label.grid()
        self.dash_nine_entry.grid()
        self.dash_y_label.grid()
        self.dash_y_entry.grid()
        self.dash_capital_C_label.grid()
        self.dash_capital_C_entry.grid()
        self.dash_capital_V_label.grid()
        self.dash_capital_V_entry.grid()


    def display_fpga_output(self):
        self.az_label = customtkinter.CTkLabel(self.output_frame, text="Az:")
        self.az_label.grid(column=0, row=2, sticky="E", padx=20)
        self.az_label.configure(font=("Arial", 14))
        self.az_entry = customtkinter.CTkEntry(self.output_frame, textvariable=self.az_var)
        self.az_entry.grid(column=1, row=2, sticky="W")
        self.az_entry.configure(font=("Arial", 14), justify="center")

        self.el_label = customtkinter.CTkLabel(self.output_frame, text="El:")
        self.el_label.grid(column=0, row=3, sticky="E", padx=20)
        self.el_label.configure(font=("Arial", 14))
        self.el_entry = customtkinter.CTkEntry(self.output_frame, textvariable=self.el_var)
        self.el_entry.grid(column=1, row=3, sticky="W")
        self.el_entry.configure(font=("Arial", 14), justify="center")

        self.x_power_label = customtkinter.CTkLabel(self.output_frame, text="X Power:")
        self.x_power_label.grid(column=0, row=4, sticky="E", padx=20)
        self.x_power_label.configure(font=("Arial", 14))
        self.x_power_entry = customtkinter.CTkEntry(self.output_frame, textvariable=self.x_power_var)
        self.x_power_entry.grid(column=1, row=4, sticky="W")
        self.x_power_entry.configure(font=("Arial", 14), justify="center")

        self.y_power_label = customtkinter.CTkLabel(self.output_frame, text="Y Power:")
        self.y_power_label.grid(column=0, row=5, sticky="E", padx=20)
        self.y_power_label.configure(font=("Arial", 14))
        self.y_power_entry = customtkinter.CTkEntry(self.output_frame, textvariable=self.y_power_var)
        self.y_power_entry.grid(column=1, row=5, sticky="W")
        self.y_power_entry.configure(font=("Arial", 14), justify="center")



    def display_chosen_command_list(self, extra_flags):

        self.command_list_label = customtkinter.CTkLabel(self.output_frame, text=f"""Command String: \t-w {self.dash_w_var.get()} \t-s {self.dash_s_var.get()} \t-e {self.dash_e_var.get()} \t-b {self.dash_b_var.get()} \t-g {self.dash_g_var.get()} 
        \t-S {self.dash_capital_S_var.get()} \t {extra_flags}  \t-8 {int(self.dash_eight_var.get())} \t-9 {int(self.dash_nine_var.get())} 
        \t\t-X \t-D {self.dash_capital_D_var.get()} \t-y {self.dash_y_var.get()} \t-V {self.dash_capital_V_var.get()} \t-C {self.dash_capital_C_var.get()} -u""")
        #-Q {state.expected_Q_VALUE_VALUE}
        self.command_list_label.grid(column=0,columnspan=2, row=12)
        self.command_list_label.configure(font=("Arial", 14), justify="center")

    def remove_chosen_command_list(self):
        print("INSIDE OF REMOVE CHOSEN COMMAND LIST")
        # if self.command_list_label is not None:
        #     self.command_list_label.destroy()
        if self.command_list_label is not None:
            print(f"DESTROYING COMMAND LIST: {self.command_list_label}")
            self.command_list_label.destroy()
            self.command_list_label = None


    def hide_fpga_output(self):
        self.az_label.grid_remove()
        self.az_entry.grid_remove()
        self.el_label.grid_remove()
        self.el_entry.grid_remove()
        self.x_power_label.grid_remove()
        self.x_power_entry.grid_remove()
        self.y_power_label.grid_remove()
        self.y_power_entry.grid_remove()
        #self.command_list_label.grid_remove()

    def check_inputs(self, mode):
        print(state.global_positioner_values["starting_azimuth_value"].get())
        try:
            print(
                f"-w {self.dash_w_var.get()} -s {self.dash_s_var.get()} -e {self.dash_e_var.get()} -b {self.dash_b_var.get()} -g {self.dash_g_var.get()} -S {self.dash_capital_S_var.get()} -8 {int(self.dash_eight_var.get())} -9 {int(self.dash_nine_var.get())} -X -D {self.dash_capital_D_var.get()}")
        except:
            input_warning = messagebox.showwarning("Warning", "Inputs entered incorrectly.")
            return 1
        if mode == "heat_map_fpga":
            if state.global_positioner_values["starting_azimuth_value"].get() == "Start Az" or state.global_positioner_values["ending_azimuth_value"].get() == "End Az" or state. global_positioner_values["starting_el_value"].get() == "Start ElBeam" or state.global_positioner_values["ending_el_value"].get() == "End ElBeam":
                input_warning = messagebox.showwarning("Warning",
                                                       f"Please enter values in the Positioner tab first.")
                return 1
            if not self.dash_eight_var.get() or not self.dash_nine_var.get():
                input_warning = messagebox.showwarning("warning", "input values")
                return 1
        return 0

    def kickback_sequence_initialization(self):
        ### Grab selected Radar
        ### SELECT KICKBACK FROM DROPDOWN

        ## CONNECT TO RADAR
        client, channel = self.fl_network_mode()

        ## REMOVE OLD REV_TUNNEL
            ### ps auxfww | grep {selected_radar}
            ### sudo kill -9 all processes with user {selected_radar}

        ### IF NECESSARY?? sudo systemctl disable radar.service
            ### powercycle
            ### repeat?
        path = 'sq/stormquant-beta/scripts/'
        stdin, stdout,stderr = client.exec_command(f"sudo bash {path}minstart.sh 3")
        ### IF ERROR???: sudo python3 init-ng.py -c 3
        ### IF USB ERROR???: sudo bash chanstart.sh 3

        stdin, stdout, stderr = client.exec_command(f"{path}sqlo.py")

        stdin, stdout, stderr = client.exec_command(f"{path}siggen-program-cw-60.sh")

        kickback_fpga_command = "./fpgaStream -S 300 -D 10 -3 -d -X -N -F -W 10 -B -w 60 -s 0.0 -e -0.5 -b 0 -g 0.5 -y 5.8 -V 6.3 -C 0.10 -u -8 200 -9 1000 | tee /tmp/kb.log"

        ## READ THE FPGA DATA ON THIS SCREEN?
        ## START POSITIONER SCAN
        # RUN APPROX 18m? give user full control of stop or stop based on time?
        #STOP POSITIONER SCAN
        #STOP FPGA

        ## Mv kb.log ~/{filename}
        # kickback-B#-R#-C#-{parabolic type}-{distance setting}-{attenuation}-{yyyymmdd}.log
            # E.g. kickback-B6-R5-C3-parabolic_umbrella-16.0in-65-20260722.log
            # Bat6 - B6
            # Radar5 - R5
            # LO Channel 3 - C3
        ## SEND TO COMPUTER? OR TO JAKES SERVER?
        ## PING JAKE

    def normal_fpga(self):

        global is_fpga_running
        is_fpga_running = True
        if_run_failure = False

        self.current_radar_key = state.radar_choice.get()
        client, channel = self.fl_network_mode()

        #CLEAR GUI OF UNNECESARY STUFF
        self.hide_initial_i_o()
        self.create_heatmap_button.grid_remove()
        self.display_fpga_output()

        self.status_var.set("Starting NORMAL")
        self.status_entry.configure(fg_color="green", text_color = "black")

        try:
            channel.send(f"cd {os.environ['FPGAPATH']}\n")
            print(f"sent: cd {os.environ['FPGAPATH']}")
            time.sleep(.2)
            # 10/2
            channel.send(
                f"""./fpgaStream -w {self.dash_w_var.get()} -s {self.dash_s_var.get()} -e {self.dash_e_var.get()} -b {self.dash_b_var.get()} -g {self.dash_g_var.get()} -S {self.dash_capital_S_var.get()} -8 {int(self.dash_eight_var.get())} -9 {int(self.dash_nine_var.get())} -X -D {self.dash_capital_D_var.get()} -y {self.dash_y_var.get()} -V {self.dash_capital_V_var.get()} -C {self.dash_capital_C_var.get()} -u\n""")
            time.sleep(.2)
            print(f"FPGA RUNNING STATE: {is_fpga_running}")
            stdin, stdout,stderr = client.exec_command("pgrep -n fpgaStream")
            self.CURRENT_FPGA_PID = stdout.read().decode('utf-8').strip()
            print(self.CURRENT_FPGA_PID)
            #self.update_textboxes()
            self.fpga_thread()
            self.display_chosen_command_list("")



        except:
            pass
        buffer = ""

        # regex accounts for zeros
        position_pattern = re.compile(
            r"position:\s*(?P<az>[+-]?\d+(?:\.\d+)?)\s+azimuth,\s*"
            r"[+-]?\d+(?:\.\d+)?,\s*plate,\s*"
            r"(?P<el>[+-]?\d+(?:\.\d+)?)\s+altitude"
        )

        # power_pattern = re.compile(
        #     r"X power:\s*(?P<xPow>[+-]?\d+\.\d+).*?"
        #     r"Y power:\s*(?P<yPow>[+-]?\d+\.\d+)"
        #     r"num:\s*(?P<num>\d+),"
        # )
        power_pattern = re.compile(
            r"X power:\s*(?P<xPow>[+-]?\d+\.\d+).*?"
            r"Y power:\s*(?P<yPow>[+-]?\d+\.\d+).*?"
            r"num:\s*(?P<num>\d+),"
        )

        failure_pattern = re.compile(
            r"failure", re.IGNORECASE
        )

        max_buffer_length = 0

        try:
            last_position = None

            self.after(0, lambda: [
                self.status_var.set("Normal Run"),
                self.run_heatmap_fpga_button.configure(state="disabled"),
                self.capture_packets_button.configure(state="disabled"),
                self.basic_fpga_button.configure(state="disabled")
            ])
            while channel.active and is_fpga_running:

                if channel.recv_ready():
                    data = channel.recv(1024).decode("iso-8859-1")
                    # TODO PRINT COMMAND TO VIEW DATA
                    print(repr(data))

                    # PUTTING RAW DATA INTO RAW CSV
                    buffer += data

                    if len(buffer) > max_buffer_length:
                        max_buffer_length = len(buffer)
                        print(f"New max buffer size: {max_buffer_length:,} characters")

                    # print(repr(buffer))
                    # captured_match = re.search(r"Captured\s+(\d+)\s+packets\.", buffer)
                    # if captured_match:
                    #     captured_count = int(captured_match.group(1))
                    #     print(f"FPGA FINISHED: captured {captured_count} packets")
                    #     is_fpga_running = False
                    #     break

                    failure_match = failure_pattern.search(buffer)
                    if failure_match:
                        print("FPGA FAILURE")
                        print(data)
                        is_fpga_running = False
                        if_run_failure = True
                        break

                    while True:
                        #position_match = position_pattern.search(buffer)
                        power_match = power_pattern.search(buffer)

                        if power_match is None:
                            print("POWER MATCH NONE")
                            break

                        # if position_match is not None and (
                        #         power_match is None or position_match.start() < power_match.start()):
                        #     last_position = position_match
                        #
                        #     buffer = buffer[position_match.end():]
                        #     continue

                        if power_match is not None:
                            print("POWER MATCH not NONE")
                            # az = float(last_position.group("az"))
                            # el = float(last_position.group("el"))
                            x_power = float(power_match.group("xPow"))
                            y_power = float(power_match.group("yPow"))
                            print(x_power, y_power)
                            self.fpga_queue.put((0,0, x_power, y_power))
                            num_value = int(power_match.group('num'))
                            #TODO PROGRESSBAR

                            #self.latest_values = (0, 0, x_power, y_power)

                            # last_position = None
                            buffer = buffer[power_match.end():]
                            continue
                elif channel.recv_stderr_ready():
                    print("FPGA FAILURE")
                    err = channel.recv_stderr(1024).decode("iso-8859-1")
                    print("STDERR:", err)
                elif channel.exit_status_ready():
                    print("Exit status:", channel.recv_exit_status())
                else:
                    time.sleep(0.005)


        except Exception as e:
            import traceback
            print(f"ERROR DURING **NORMAL** FPGASTREAM PROCESSING: {e}")
            traceback.print_exc()

        finally:
            is_fpga_running = False


            if channel is not None:
                try:
                    channel.send("^S\n")
                    channel.send("^C\n")
                    channel.send("\x03")
                    time.sleep(0.2)
                except Exception as e:
                    pass
            if client is not None:
                client.close()

            print("RUN FINISHED - in FINALLY OF normal_fpga")
            if if_run_failure:
                self.status_var.set("FPGA FAILURE")
                self.status_entry.configure(fg_color="yellow", text_color="black")
            else:
                self.status_var.set("FINISHED")
                self.status_entry.configure(fg_color="white", text_color="black")
            # print(f"Maximum buffer size: {max_buffer_length:,} characters")
            self.hide_fpga_output()
            self.replace_initial_i_o()
            self.create_heatmap_button.grid()
            self.capture_packets_button.configure(state="normal")
            self.run_heatmap_fpga_button.configure(state="normal")
            self.basic_fpga_button.configure(state="normal")
            #self.latest_values = None
            self.remove_chosen_command_list()
            self.az_var.set("")
            self.el_var.set("")
            self.x_power_var.set("")
            self.y_power_var.set("")
            self.fpga_queue.put(None)
            #TODO DO I NEED TO JOIN THIS?
            #self.fpga_queue.join()




    def image_viewer(self):
        # self.hide_initial_i_o()
        # self.status_entry.grid_remove()
        # self.status_label.grid_remove()
        print("HELLO")
        # file_path = filedialog.askopenfilename(
        #     title="Select a JPG Image",
        #     filetypes=[
        #         ("JPEG files", "*.jpg *.jpeg"),
        #         ("All image files", "*.jpg *.jpeg *.png *.bmp *.gif"),
        #     ],
        # )
        # if not file_path:
        #     return
        #
        # img = Image.open(file_path)
        # img.thumbnail((760, 500), Image.Resampling.LANCZOS)
        #
        # # Convert to a Tkinter-compatible PhotoImage
        # self.current_photo = ImageTk.PhotoImage(img)
        # self.image_label = tk.Label(self.output_frame, image=self.current_photo)
        # self.image_label.grid(row=0, column=0, columnspan=2, sticky="nsew")

        self.image_carousel = ImageCarousel(self.output_frame)

    def set_initial_pulse_values(self, choice):
        if choice == "Default":
            self.radar_checkout_settings()
            print("RADAR CHECKOUT/DEFAULT")

        elif choice == "Kickback":
            self.kickback_settings()

            print("KICKBACK")
        elif choice == "Balloon":
            self.ballon_0_8_pulse()
            print("BALLOON")
        elif choice == "Radar Checkout":
            self.radar_checkout_settings()
            print("RADAR CHECKOUT")
        else:
            print("ERROR IN DROPDOWN")

    # def pulse_image(self):
    #     return "practice_pulse.png"

    def kickback_settings(self):
        #b s w e g
        # ./fpgaStream -S 300 -D 10 -3 -d -X -N -F -W 10 -B -w 60 -s 0.0 -e -0.5 -b 0 -g 0.5 -y 5.8 -V 6.3 -C 0.10 -u -8 200 -9 1000
        self.fpga_command_string = "./fpgaStream -S 300 -D 10 -3 -d -X -N -F -W 10 -B -w 60 -s 0.0 -e -0.5 -b 0 -g 0.5 -y 5.8 -V 6.3 -C 0.10 -u -8 200 -9 1000"
        self.destroy_existing_timing_graph()
        self.dash_capital_S_var.set(300)
        self.dash_capital_D_var.set(10)
        self.dash_w_var.set(60)
        self.dash_s_var.set(0.0)
        self.dash_e_var.set(-0.5)
        self.dash_b_var.set(0)
        self.dash_g_var.set(0.5)
        self.dash_y_var.set(5.8)
        self.dash_capital_V_var.set(6.3)
        self.dash_capital_C_var.set(0.1)
        self.dash_eight_var.set(200)
        self.dash_nine_var.set(1000)
        state.global_positioner_values["starting_azimuth_value"].set("0.0")
        state.global_positioner_values["ending_azimuth_value"].set("360")
        state.global_positioner_values["starting_el_value"].set("45")
        state.global_positioner_values["ending_el_value"].set("0.0")
        state.global_positioner_values["speed_value"].set("12.0")
        state.global_positioner_values["increment_value"].set("1.5")
        state.global_positioner_values["repeat_value"].set("1")
        state.global_positioner_values["positioner_mode_value"].set("ppi")


        fig = timing_graph_gen.plotting(0, 0.0, 60, -0.5, 0.5)
        self.timing_canvas = FigureCanvasTkAgg(fig,self.timing_image_frame)
        self.timing_canvas.draw()
        self.timing_canvas.get_tk_widget().grid(column=0, row=0)

    def radar_checkout_settings(self):
        #./fpgaStream -S 1250 -D 250 -w 61.0 -s 0.0 -e -0.5 -b 0 -g 0.5 -y 5.8 -V 6.3 -C 0.1 -u
        self.fpga_command_string = "./fpgaStream -S 1250 -D 250 -w 61.0 -s 0.0 -e -0.5 -b 0 -g 0.5 -y 5.8 -V 6.3 -C 0.1 -u"
        self.destroy_existing_timing_graph()
        self.dash_capital_S_var.set(1250)
        self.dash_capital_D_var.set(250)
        self.dash_w_var.set(61)
        self.dash_s_var.set(0.0)
        self.dash_e_var.set(-0.5)
        self.dash_b_var.set(0)
        self.dash_g_var.set(0.5)
        self.dash_y_var.set(5.8)
        self.dash_capital_V_var.set(6.3)
        self.dash_capital_C_var.set(0.1)

        fig = timing_graph_gen.plotting(1, 0.0, 61, -0.5, 0.5)
        self.timing_canvas = FigureCanvasTkAgg(fig,self.timing_image_frame)
        self.timing_canvas.draw()
        self.timing_canvas.get_tk_widget().grid(column=0, row=0)


    def ballon_0_8_pulse(self):
        self.destroy_existing_timing_graph()
        self.fpga_command_string = "./fpgaStream -S 800 -D 200 -w 0.15 -s 0.75 -e 0.30 -b 1.15 -g 0.25 -y 6.25 -V 2.0 -C 0.1 -u"
        #./fpgaStream -S 800 -D 200 -w 0.15 -s 0.75 -e 0.30 -b 1.15 -g 0.25 -y 6.25 -V 2.0 -C 0.1 -u
        self.dash_capital_S_var.set(800)
        self.dash_capital_D_var.set(200)
        self.dash_w_var.set(0.15)
        self.dash_s_var.set(0.75)
        self.dash_e_var.set(0.3)
        self.dash_b_var.set(1.15)
        self.dash_g_var.set(0.25)
        self.dash_y_var.set(6.25)
        self.dash_capital_V_var.set(2.0)
        self.dash_capital_C_var.set(0.1)

        self.create_timing_fig(1.15, 0.75, 0.15, 0.3, 0.25)

        # fig = graph_2.plotting(1.15, 0.75, 0.15, 0.3, 0.25)
        #
        # self.pulse_canvas = FigureCanvasTkAgg(fig, self.pulse_image_frame)
        # self.pulse_canvas.draw()
        # self.pulse_canvas.get_tk_widget().grid(column=0, row=0)

    def default_radar_checkout(self):
        #./fpgaStream -S 1250 -D 250 -w 61.0 -s 0.0 -e -0.5 -b 0 -g 0.5 -y 5.8 -V 6.3 -C 0.1 -u
        self.fpga_command_string = "./fpgaStream -S 1250 -D 250 -w 61.0 -s 0.0 -e -0.5 -b 0 -g 0.5 -y 5.8 -V 6.3 -C 0.1 -u"
        self.dash_capital_S_var.set(1250)
        self.dash_capital_D_var.set(250)
        self.dash_w_var.set(61)
        self.dash_s_var.set(0.0)
        self.dash_e_var.set(0.5)
        self.dash_b_var.set(0)
        self.dash_g_var.set(0.5)
        self.dash_y_var.set(5.8)
        self.dash_capital_V_var.set(6.3)
        self.dash_capital_C_var.set(0.1)

    def destroy_existing_timing_graph(self):
        if self.timing_canvas is not None:
            self.timing_canvas.get_tk_widget().destroy()

    def recalculate_timing(self):
        self.destroy_existing_timing_graph()
        try:
            new_b = self.dash_b_var.get()
            new_s = self.dash_s_var.get()
            new_w = self.dash_w_var.get()
            new_e = self.dash_e_var.get()
            new_g = self.dash_g_var.get()
        except Exception as e:
            self.status_var.set("Check timing inputs")
            print(f"ERROR in RECALCULATE TIMING: {e}")
            return False

        try:
            self.create_timing_fig(new_b, new_s, new_w, new_e, new_g)
        except Exception as e:
            self.status_var.set("Timing Graph Failed")
            print(f"ERROR in RECALCULATE TIMING: {e}")
            return False
        # fig = graph_2.plotting(new_b,new_s,new_w, new_e, new_g)
        # self.pulse_canvas = FigureCanvasTkAgg(fig,self.pulse_image_frame)
        # self.pulse_canvas.draw()
        # self.pulse_canvas.get_tk_widget().grid(column=0, row=0)


    def create_timing_fig(self, b,s,w,e,g):
        fig = timing_graph_gen.plotting(b, s, w, e, g)
        if fig is False:
            self.status_var.set("CHECK INPUTS")
        else:
            self.timing_canvas = FigureCanvasTkAgg(fig,self.timing_image_frame)
            self.timing_canvas.draw()
            self.timing_canvas.get_tk_widget().grid(column=0, row=0)




class ImageCarousel(customtkinter.CTkFrame):
    def __init__(self, parent, folder_path=None, **kwargs):
        super().__init__(master=parent, **kwargs)

        if not folder_path:
            folder_path = filedialog.askdirectory(title="Select Folder", initialdir="./generatedHeatmaps")
        if not folder_path:
            return

        self.image_paths = sorted(
            os.path.join(folder_path, f)
            for f in os.listdir(folder_path)
            if f.lower().endswith((".jpg", ".jpeg"))
        )

        if not self.image_paths:
            messagebox.showinfo("No Images", "No .jpg files found in that folder.")
            return

        self.index = 0
        self.current_photo = None  # Keep reference to prevent garbage collection

        # Image display area
        self.image_label = tk.Label(bg="#1e1e1e")
        self.image_label.pack(expand=True, fill="both", padx=20, pady=10)

        # Bottom navigation bar
        self.nav_frame = tk.Frame(bg="#2d2d2d")
        self.nav_frame.pack(fill="x", side="bottom")

        # self.image_label = tk.Label(self, bg="#1e1e1e")
        # self.image_label.grid(row=0, column=0, padx=20, pady=10)


        self.prev_btn = tk.Button(
            self.nav_frame, text="◀ Previous", command=self.prev_image, width=12
        )
        self.prev_btn.pack(side="left", padx=15, pady=10)

        self.status_label = tk.Label(
            self.nav_frame, text="", fg="white", bg="#2d2d2d", font=("sans-serif", 10)
        )
        self.status_label.pack(side="left", expand=True)

        self.next_btn = tk.Button(
            self.nav_frame, text="Next ▶", command=self.next_image, width=12
        )
        self.next_btn.pack(side="right", padx=15, pady=10)

        self.close_btn = tk.Button(self.nav_frame, text="Close", command=self.close_window)
        self.close_btn.pack(side="right", padx=15, pady=10)

        # Keyboard & mouse wheel bindings
        self.bind("<Left>", lambda e: self.prev_image())
        self.bind("<Right>", lambda e: self.next_image())
        self.bind("<Button-4>", lambda e: self.prev_image())  # Linux scroll up
        self.bind("<Button-5>", lambda e: self.next_image())  # Linux scroll down
        self.bind("<Escape>", lambda e: self.destroy())

        self.show_image()

    def show_image(self):
        path = self.image_paths[self.index]
        img = Image.open(path)

        # Resize proportionally to fit inside 760x500
        img.thumbnail((760, 500), Image.Resampling.LANCZOS)
        self.current_photo = ImageTk.PhotoImage(img)

        self.image_label.config(image=self.current_photo)
        filename = os.path.basename(path)
        self.status_label.config(
            text=f"{filename}   ({self.index + 1} / {len(self.image_paths)})"
        )

    def next_image(self):
        self.index = (self.index + 1) % len(self.image_paths)
        self.show_image()

    def prev_image(self):
        self.index = (self.index - 1) % len(self.image_paths)
        self.show_image()

    def close_window(self):
        self.image_label.destroy()
        self.nav_frame.destroy()
