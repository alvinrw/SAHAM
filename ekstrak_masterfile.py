import os
import csv
import re
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox

# --- Fungsi Inti Pemrosesan Data ---

def process_files_and_save_separately(input_directory, output_directory):
    """
    Memproses setiap file TXT dengan pola StatisEfekYYYYMMDD.txt secara rekursif, 
    menambahkan kolom tanggal (MM-DD-YYYY), dan menyimpan hasilnya ke file CSV terpisah 
    di direktori output.
    """
    
    file_pattern = re.compile(r"StatisEfek(\d{8})\.txt$")
    total_files_processed = 0
    
    # Pastikan folder output ada
    os.makedirs(output_directory, exist_ok=True)
    
    update_status(f"Memulai pemrosesan dari: {input_directory}", "info")
    update_status(f"File CSV akan disimpan di: {output_directory}", "info")
    update_status("-" * 50, "info")
    
    # Iterasi melalui direktori utama dan subdirektori (recursive)
    for root, _, files in os.walk(input_directory):
        for filename in files:
            # 1. Cek pola nama file dan ekstrak tanggal
            match = file_pattern.match(filename)
            
            if match:
                date_str_original = match.group(1) # Contoh: '20250829'
                
                # Ubah format tanggal YYYYMMDD menjadi MM-DD-YYYY
                try:
                    date_object = datetime.strptime(date_str_original, "%Y%m%d")
                    new_date_format = date_object.strftime("%m-%d-%Y") # Contoh: '08-29-2025'
                except ValueError:
                    update_status(f"⚠️ Gagal memformat tanggal dari nama file {filename}. Melewatkan.", "warning")
                    continue

                # Tentukan path file input (mencoba kedua struktur: nested dan flat)
                folder_name = filename.replace(".txt", "")
                
                # Coba struktur nested: root/nama_file_tanpa_ekstensi/nama_file_dengan_ekstensi
                input_file_path = os.path.join(root, folder_name, filename)
                
                if not os.path.exists(input_file_path):
                    # Coba struktur flat: root/nama_file_dengan_ekstensi
                    input_file_path = os.path.join(root, filename)
                    if not os.path.exists(input_file_path):
                        update_status(f"⚠️ File tidak ditemukan di {input_file_path}. Melewatkan.", "warning")
                        continue
                
                # 2. Tentukan path file output (di folder output yang dipilih pengguna)
                output_filename = filename.replace(".txt", ".csv")
                output_file_path = os.path.join(output_directory, output_filename)
                
                # --- Proses Pembacaan File TXT ---
                update_status(f"▶️ Memproses: {filename} -> {output_filename} (Tgl: {new_date_format})", "info")
                
                try:
                    # Baca file TXT
                    with open(input_file_path, "r", encoding="latin-1") as f:
                        file_rows = []
                        for line in f:
                            line = line.strip()
                            if not line:
                                continue
                            cols = [c.strip() for c in line.split("|")]
                            file_rows.append(cols)

                        if len(file_rows) < 2: # Minimal 1 header + 1 baris data
                            update_status(f"   (File {filename} kosong atau hanya berisi header. Melewatkan.)", "info")
                            continue
                            
                        # Pisahkan header dan data
                        current_header = file_rows[0]
                        current_data = file_rows[1:]
                        
                        # 3. Persiapkan data output
                        output_data = []
                        
                        # Tambahkan kolom Tanggal_Efek ke header
                        output_data.append(current_header + ["Tanggal_Efek"])

                        # Tambahkan tanggal ke setiap baris data
                        for row in current_data:
                            if len(row) == len(current_header):
                                 output_data.append(row + [new_date_format])
                            else:
                                update_status(f"   (Baris data di {filename} dengan panjang tidak sesuai dilewatkan.)", "warning")
                                
                    # 4. Tulis data ke file CSV terpisah
                    with open(output_file_path, "w", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        writer.writerows(output_data)
                        
                    total_files_processed += 1
                    update_status(f"   Berhasil disimpan di: {output_file_path}", "success")


                except Exception as e:
                    update_status(f"❌ Terjadi kesalahan saat memproses file {input_file_path}: {e}", "error")

    # 5. Selesai
    update_status("-" * 50, "info")
    if total_files_processed > 0:
        update_status(f"✨ Selesai! Total {total_files_processed} file berhasil diproses.", "success")
        messagebox.showinfo("Selesai", f"Total {total_files_processed} file berhasil diproses dan disimpan secara terpisah di:\n{output_directory}")
    else:
        update_status("⚠️ Tidak ada file StatisEfek yang ditemukan atau berhasil diproses.", "warning")
        messagebox.showwarning("Peringatan", "Tidak ada file StatisEfek yang ditemukan atau berhasil diproses.")

# --- Fungsi GUI (Tidak ada perubahan signifikan, hanya penamaan variabel) ---

def select_input_folder():
    """Membuka dialog untuk memilih folder input."""
    folder_selected = filedialog.askdirectory(title="Pilih Folder Utama (Contoh: Master File/25)")
    if folder_selected:
        input_folder_var.set(folder_selected)
        update_status(f"Folder Input Dipilih: {folder_selected}", "info")

def select_output_folder():
    """Membuka dialog untuk memilih folder tempat menyimpan file CSV."""
    folder_selected = filedialog.askdirectory(title="Pilih Folder untuk Menyimpan File CSV Output")
    if folder_selected:
        output_folder_var.set(folder_selected)
        update_status(f"Folder Output Dipilih: {folder_selected}", "info")

def start_processing():
    """Memanggil fungsi pemrosesan utama."""
    input_dir = input_folder_var.get()
    output_dir = output_folder_var.get()

    if not input_dir or not os.path.isdir(input_dir):
        messagebox.showerror("Error", "Mohon pilih folder input yang valid terlebih dahulu.")
        return
    
    if not output_dir:
        messagebox.showerror("Error", "Mohon tentukan folder output untuk menyimpan hasil CSV.")
        return

    # Mulai proses pemrosesan
    process_files_and_save_separately(input_dir, output_dir)
    
def update_status(message, level="info"):
    """Memperbarui teks di status log GUI."""
    if level == "error":
        color = "red"
    elif level == "success":
        color = "green"
    elif level == "orange":
        color = "orange"
    else:
        color = "black"
        
    status_text.insert(tk.END, message + "\n", level)
    status_text.see(tk.END) # Scroll ke bawah
    status_text.update()


# --- Setup GUI (Tkinter) ---

root = tk.Tk()
root.title("Konverter StatisEfek TXT ke CSV (Output Terpisah)")
root.geometry("650x450")

# Variabel untuk menyimpan path yang dipilih
input_folder_var = tk.StringVar()
output_folder_var = tk.StringVar() 

# --- Frame Input ---
input_frame = tk.LabelFrame(root, text="Direktori Input", padx=10, pady=10)
input_frame.pack(padx=10, pady=5, fill="x")

tk.Label(input_frame, text="1. Folder Utama File TXT (Contoh: /25):").pack(anchor="w")
input_entry = tk.Entry(input_frame, textvariable=input_folder_var, width=60)
input_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
tk.Button(input_frame, text="Pilih Folder", command=select_input_folder).pack(side="left")

# --- Frame Output ---
output_frame = tk.LabelFrame(root, text="Direktori Output", padx=10, pady=10)
output_frame.pack(padx=10, pady=5, fill="x")

tk.Label(output_frame, text="2. Folder untuk Menyimpan Hasil CSV:").pack(anchor="w")
output_entry = tk.Entry(output_frame, textvariable=output_folder_var, width=60)
output_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
tk.Button(output_frame, text="Pilih Folder", command=select_output_folder).pack(side="left")

# --- Tombol Proses ---
tk.Button(root, text="Mulai Ekstraksi dan Konversi (Output Terpisah)", command=start_processing, 
          height=2, bg="#008CBA", fg="white", font=('Arial', 10, 'bold')).pack(pady=10, fill="x", padx=10)

# --- Status Log ---
status_frame = tk.LabelFrame(root, text="Log Status Pemrosesan", padx=5, pady=5)
status_frame.pack(padx=10, pady=5, fill="both", expand=True)

scrollbar = tk.Scrollbar(status_frame)
scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

status_text = tk.Text(status_frame, wrap="word", yscrollcommand=scrollbar.set, height=10)
status_text.tag_config('error', foreground='red')
status_text.tag_config('success', foreground='green')
status_text.tag_config('warning', foreground='orange')
status_text.tag_config('info', foreground='black')
status_text.pack(fill="both", expand=True)

scrollbar.config(command=status_text.yview)

# Pesan awal
update_status("Selamat datang! Pilih folder input dan folder output, lalu klik 'Mulai'.", "info")

# Jalankan GUI
root.mainloop()