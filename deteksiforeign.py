import pandas as pd
import os
import glob
import re
from datetime import datetime

# --- Konfigurasi Folder ---
# Tentukan folder tempat semua file CSV Anda tersimpan
CSV_FOLDER = "Master File/hasil" 
# Pola untuk mencari semua file CSV
CSV_PATTERN = os.path.join(CSV_FOLDER, "StatisEfek*.csv")
# Pola regex untuk mengekstrak tanggal dari nama file StatisEfekYYYY-MM-DD.csv
DATE_PATTERN = re.compile(r"StatisEfek(\d{4}-\d{2}-\d{2})\.csv$")

# --- Fungsi Pembantu ---

def format_angka(num, decimal_places=0):
    """
    Memformat angka menjadi format ribuan dengan titik sebagai pemisah
    (sesuai gaya Indonesia/Eropa) dan koma sebagai desimal.
    """
    try:
        num = float(num)
        
        # Gunakan locale-aware formatting untuk memisahkan ribuan
        if decimal_places == 0:
            format_string = f"{{:,.0f}}".format(num)
        else:
            format_string = f"{{:,.{decimal_places}f}}".format(num)
            
        # Ganti pemisah default (koma) menjadi titik untuk ribuan, dan titik menjadi koma untuk desimal
        return format_string.replace(",", "#").replace(".", ",").replace("#", ".")
    except:
        return str(num)

def load_all_csv_data():
    """Mencari, membaca, dan menggabungkan semua file CSV di folder."""
    all_files = glob.glob(CSV_PATTERN)
    if not all_files:
        print(f"❌ Error: Tidak ditemukan file CSV di folder '{CSV_FOLDER}' dengan pola StatisEfek*.csv")
        return None

    df_list = []
    
    print(f"✅ Ditemukan {len(all_files)} file CSV. Memulai penggabungan...")

    for file_path in all_files:
        try:
            # 1. Baca file
            temp_df = pd.read_csv(file_path)
            
            # 2. Bersihkan nama kolom
            temp_df.columns = [c.strip() for c in temp_df.columns]
            
            # 3. Ekstrak Tanggal Efek dari nama file
            filename = os.path.basename(file_path)
            match = DATE_PATTERN.search(filename)
            
            date_str = "N/A"
            if match:
                date_original = match.group(1) # YYYY-MM-DD
                # Konversi ke format tampilan DD-MM-YYYY
                try:
                    date_obj = datetime.strptime(date_original, "%Y-%m-%d")
                    date_str = date_obj.strftime("%d-%m-%Y") 
                except ValueError:
                    date_str = date_original

            temp_df['Tanggal Efek'] = date_str
            df_list.append(temp_df)
            
        except Exception as e:
            print(f"⚠️ Gagal membaca atau memproses file {file_path}: {e}")
            continue

    if not df_list:
        return None

    # Gabungkan semua DataFrame menjadi satu
    combined_df = pd.concat(df_list, ignore_index=True)
    
    # Konversi kolom numerik yang mungkin dibaca sebagai string
    numeric_cols = ['Volume (Sh)', 'Value (Rp)', 'Num. of Sec', 'Closing Price', 'Nominal Value', 'Local (%)', 'Foreign (%)', 'Total (%)']
    for col in numeric_cols:
        if col in combined_df.columns:
            # Ganti koma dengan titik untuk konversi float, lalu konversi ke numerik
            combined_df[col] = combined_df[col].astype(str).str.replace(',', '.', regex=False)
            combined_df[col] = pd.to_numeric(combined_df[col], errors='coerce')

    print(f"✅ Penggabungan selesai. Total {len(combined_df)} baris data mentah.")
    # Kita tidak drop_duplicates di sini, tapi di cek_porsi setelah pengurutan
    return combined_df

# --- Fungsi Utama Pengecekan Porsi ---

def cek_porsi(df, kode_saham):
    """Mencari dan menampilkan informasi saham secara detail dan riwayat."""
    
    kode_saham = kode_saham.upper().strip()
    
    # 1. Filter data untuk kode saham yang diminta
    result_df = df[df["Code"] == kode_saham].copy()

    if result_df.empty:
        print(f"\n=============================================")
        print(f"❌ Saham '{kode_saham}' tidak ditemukan dalam data gabungan!")
        print(f"=============================================\n")
        return

    # >>> LANGKAH KRUSIAL: Konversi dan Pengurutan Tanggal <<<
    
    # Konversi 'Tanggal Efek' ke tipe datetime agar bisa diurutkan secara kronologis
    result_df['Tanggal Efek Datetime'] = pd.to_datetime(result_df['Tanggal Efek'], format='%d-%m-%Y', errors='coerce')
    
    # Urutkan berdasarkan kolom datetime (terbaru ke terlama)
    result_df = result_df.sort_values(by='Tanggal Efek Datetime', ascending=False)
    
    # Hapus kolom datetime sementara
    result_df = result_df.drop(columns=['Tanggal Efek Datetime'])
    
    # Hapus duplikasi (jika ada, biarkan yang terbaru/pertama dari pengurutan)
    result_df = result_df.drop_duplicates(subset=['Code', 'Tanggal Efek'], keep='first')
    
    # 2. Ambil data terbaru
    if result_df.empty:
        print(f"\n❌ Tidak ada data valid ditemukan untuk saham '{kode_saham}'.")
        return
        
    latest_data = result_df.iloc[0]

    # --- Hitungan dan Formatting ---
    
    # ... (Penghitungan dan Formatting seperti sebelumnya)
    jumlah_lembar = latest_data['Num. of Sec'] if 'Num. of Sec' in latest_data else 0
    jumlah_lot = jumlah_lembar // 100 if jumlah_lembar else 0
    volume_lembar = latest_data['Volume (Sh)'] if 'Volume (Sh)' in latest_data else 0
    nilai_rp = latest_data['Value (Rp)'] if 'Value (Rp)' in latest_data else 0
    
    jumlah_lembar_fmt = format_angka(jumlah_lembar)
    jumlah_lot_fmt = format_angka(jumlah_lot)
    volume_lembar_fmt = format_angka(volume_lembar)
    nilai_rp_fmt = format_angka(nilai_rp, 2) 
    
    # --- Output Terminal (Informasi Detail Terbaru) ---
    print("\n" + "=" * 55)
    print(f" 📜 INFORMASI SAHAM TERBARU: {kode_saham}")
    print("=" * 55)
    print(f"Tanggal Efek Terakhir : {latest_data['Tanggal Efek']}")
    print(f"Nama Emiten           : {latest_data['Description']}")
    print(f"Sektor                : {latest_data['Sector']}")
    print("-" * 55)
    print(f"Closing Price         : Rp {format_angka(latest_data['Closing Price'])}")
    print(f"Nominal Value         : Rp {format_angka(latest_data['Nominal Value'])}")
    print(f"Total Saham Tercatat  : {jumlah_lembar_fmt} Lembar ({jumlah_lot_fmt} Lot)")
    print("-" * 55)
    print(f"Volume Transaksi      : {volume_lembar_fmt} Lembar")
    print(f"Nilai Transaksi       : Rp {nilai_rp_fmt}")
    print("-" * 55)
    print(f"Porsi Lokal           : {format_angka(latest_data['Local (%)'], 2)}%")
    print(f"Porsi Asing           : {format_angka(latest_data['Foreign (%)'], 2)}%")
    print(f"Total Porsi Tercatat  : {format_angka(latest_data['Total (%)'], 2)}%")
    print("=" * 55 + "\n")
    
    
    # 3. Tampilkan Riwayat Porsi (Tidak ada batasan .head(5) lagi)
    if len(result_df) > 1:
        print("📊 RIWAYAT PORSI LOKAL & ASING (Semua Periode):")
        
        # Ambil semua data riwayat yang sudah diurutkan
        history_cols = ['Tanggal Efek', 'Local (%)', 'Foreign (%)', 'Total (%)', 'Closing Price']
        history_df = result_df[history_cols].copy()

        # Format angka agar lebih rapi di terminal
        for col in ['Local (%)', 'Foreign (%)', 'Total (%)']:
            history_df[col] = history_df[col].apply(lambda x: format_angka(x, 2) + "%")
        history_df['Closing Price'] = history_df['Closing Price'].apply(lambda x: "Rp " + format_angka(x))
        
        # Kolom sudah urut dari Terbaru ke Terlama
        print(history_df.to_string(index=False))
        print("\n" + "=" * 55 + "\n")
    
# --- Eksekusi Program Utama ---

if __name__ == "__main__":
    # 1. Muat dan Gabungkan semua data
    combined_data = load_all_csv_data()

    if combined_data is not None:
        # 2. Loop untuk input pengguna
        while True:
            try:
                kode = input("Masukkan kode saham (atau ketik 'EXIT' untuk keluar): ")
                if kode.upper() == 'EXIT':
                    print("Program diakhiri. Sampai jumpa!")
                    break
                
                if kode.strip():
                    cek_porsi(combined_data, kode)
                else:
                    print("Mohon masukkan kode saham yang valid.")
            
            except KeyboardInterrupt:
                print("\nProgram diakhiri. Sampai jumpa!")
                break