import pandas as pd
import os
import glob
from datetime import datetime
import numpy as np 

# --- Konfigurasi ---
CSV_FOLDER = "hasil_balanced" 
CSV_PATTERN = os.path.join(CSV_FOLDER, "Balancepos*.csv")

# Tentukan kolom-kolom untuk Porsi Total Lembar Saham
LOCAL_TOTAL_COL = 'Total'       
FOREIGN_TOTAL_COL = 'Total.1'   
SEC_NUM_COL = 'Sec. Num'
PRICE_COL = 'Price'

# --- Fungsi Pembantu ---

def format_angka(num, decimal_places=0):
    """Memformat angka menjadi format ribuan dengan titik."""
    try:
        num = float(num)
        if decimal_places == 0:
            format_string = f"{{:,.0f}}".format(num)
        else:
            format_string = f"{{:,.{decimal_places}f}}".format(num)
            
        return format_string.replace(",", "#").replace(".", ",").replace("#", ".")
    except:
        return "N/A"

def format_perubahan(percent_change):
    """Memformat persentase perubahan dengan warna simbol."""
    try:
        percent_change = float(percent_change)
        if percent_change > 0:
            return f"🟢 +{format_angka(percent_change, 2)}%"
        elif percent_change < 0:
            return f"🔴 {format_angka(percent_change, 2)}%"
        else:
            return f"⚪ {format_angka(percent_change, 2)}%"
    except:
        return "⚪ 0.00%"

def load_and_combine_data():
    """Mencari, membaca, dan menggabungkan semua file CSV Balancepos."""
    all_files = glob.glob(CSV_PATTERN)
    if not all_files:
        print(f"❌ Error: Tidak ditemukan file CSV di folder '{CSV_FOLDER}'")
        return None

    df_list = []
    
    print(f"✅ Ditemukan {len(all_files)} file CSV Balancepos. Memulai penggabungan...")

    for file_path in all_files:
        try:
            # Coba baca dengan encoding berbeda
            try:
                temp_df = pd.read_csv(file_path, encoding='utf-8')
            except:
                temp_df = pd.read_csv(file_path, encoding='latin-1')
            
            temp_df.columns = [c.strip() for c in temp_df.columns]
            df_list.append(temp_df)
        except Exception as e:
            print(f"⚠️ Gagal membaca atau memproses file {file_path}: {e}")
            continue

    if not df_list:
        return None

    combined_df = pd.concat(df_list, ignore_index=True)
    
    # --- Pembersihan dan Pemformatan Data ---
    
    # 1. Konversi Tanggal - cari kolom tanggal
    date_columns = ['Date', 'Tanggal_Efek']
    date_col_found = None
    
    for col in date_columns:
        if col in combined_df.columns:
            date_col_found = col
            break
    
    if date_col_found:
        # Coba beberapa format tanggal
        for fmt in ['%d-%b-%Y', '%d-%B-%Y', '%m-%d-%Y', '%Y-%m-%d']:
            try:
                combined_df['Tanggal_Efek_DT'] = pd.to_datetime(combined_df[date_col_found], format=fmt, errors='coerce')
                if combined_df['Tanggal_Efek_DT'].notna().sum() > 0:
                    break
            except:
                continue
        
        # Jika masih gagal, gunakan parser default
        if combined_df['Tanggal_Efek_DT'].isna().all():
            combined_df['Tanggal_Efek_DT'] = pd.to_datetime(combined_df[date_col_found], errors='coerce')
    else:
        print("❌ Tidak ditemukan kolom tanggal dalam data")
        return None
    
    combined_df.dropna(subset=['Tanggal_Efek_DT'], inplace=True)
    
    # 2. Konversi kolom numerik yang diperlukan
    numeric_cols = [SEC_NUM_COL, PRICE_COL, LOCAL_TOTAL_COL, FOREIGN_TOTAL_COL]
    for col in numeric_cols:
        if col in combined_df.columns:
            combined_df[col] = pd.to_numeric(combined_df[col], errors='coerce')

    # 3. Hitung Persentase Porsi dari Total Saham Tercatat (Sec. Num)
    denominator = combined_df[SEC_NUM_COL].replace(0, np.nan) 

    combined_df['Porsi_Lokal_Persen'] = (combined_df[LOCAL_TOTAL_COL] / denominator) * 100
    combined_df['Porsi_Asing_Persen'] = (combined_df[FOREIGN_TOTAL_COL] / denominator) * 100
    
    # 4. Hitung Nilai Pasar (Duit)
    combined_df['Nilai_Asing_Miliar'] = (combined_df[FOREIGN_TOTAL_COL] * combined_df[PRICE_COL]) / 1_000_000_000
    combined_df['Nilai_Lokal_Miliar'] = (combined_df[LOCAL_TOTAL_COL] * combined_df[PRICE_COL]) / 1_000_000_000
    
    # Ganti nama kolom untuk kejelasan
    rename_dict = {
        LOCAL_TOTAL_COL: 'Total_Lembar_Lokal',
        FOREIGN_TOTAL_COL: 'Total_Lembar_Asing',
        SEC_NUM_COL: 'Total_Saham_Tercatat',
        PRICE_COL: 'Harga'
    }
    
    # Hanya rename kolom yang ada
    rename_dict = {k: v for k, v in rename_dict.items() if k in combined_df.columns}
    combined_df.rename(columns=rename_dict, inplace=True)
    
    combined_df.dropna(subset=['Total_Saham_Tercatat'], inplace=True)

    print(f"✅ Penggabungan dan perhitungan data selesai. Total {len(combined_df)} baris data.")
    return combined_df.drop_duplicates(subset=['Code', 'Tanggal_Efek_DT']).sort_values('Tanggal_Efek_DT')

# --- BANDARMOLOGY SCANNER ---

def bandarmology_scanner(df):
    """Scanner bandarmology khusus untuk saham dengan porsi asing > lokal"""
    
    print("\n" + "="*80)
    print("🎯 BANDARMOLOGY SCANNER - ASING DOMINAN")
    print("="*80)
    print("🔄 Menganalisis pola akumulasi & distribusi...")
    
    # Dapatkan dua periode terakhir untuk setiap saham
    latest_dates = df.groupby('Code')['Tanggal_Efek_DT'].nlargest(2).reset_index()
    latest_dates = latest_dates.groupby('Code').head(2)
    
    # Gabungkan dengan data utama
    comparison_data = pd.merge(latest_dates[['Code', 'Tanggal_Efek_DT']], df, on=['Code', 'Tanggal_Efek_DT'], how='left')
    
    # Pastikan setiap saham memiliki 2 periode data
    saham_dengan_2_periode = comparison_data.groupby('Code').filter(lambda x: len(x) == 2)
    
    if saham_dengan_2_periode.empty:
        print("❌ Tidak cukup data untuk analisis bandarmology")
        return
    
    # Urutkan dan buat pivot
    saham_dengan_2_periode = saham_dengan_2_periode.sort_values(['Code', 'Tanggal_Efek_DT'], ascending=[True, False])
    
    # Buat kolom untuk identifikasi periode
    saham_dengan_2_periode['Periode'] = saham_dengan_2_periode.groupby('Code').cumcount() + 1
    
    # Pivot untuk membandingkan dua periode
    pivot_data = saham_dengan_2_periode.pivot_table(
        index='Code', 
        columns='Periode', 
        values=['Porsi_Lokal_Persen', 'Porsi_Asing_Persen', 'Total_Lembar_Lokal', 'Total_Lembar_Asing', 'Harga', 'Nilai_Asing_Miliar']
    ).reset_index()
    
    # Flatten column names
    pivot_data.columns = [f"{col[0]}_{col[1]}" if col[1] != '' else col[0] for col in pivot_data.columns]
    
    # Hitung perubahan
    pivot_data['Perubahan_Lokal'] = pivot_data['Porsi_Lokal_Persen_2'] - pivot_data['Porsi_Lokal_Persen_1']
    pivot_data['Perubahan_Asing'] = pivot_data['Porsi_Asing_Persen_2'] - pivot_data['Porsi_Asing_Persen_1']
    pivot_data['Perubahan_Harga'] = ((pivot_data['Harga_2'] - pivot_data['Harga_1']) / pivot_data['Harga_1']) * 100
    
    # FILTER: Hanya saham dengan porsi asing > lokal di periode terakhir
    kondisi_asing_dominan = pivot_data['Porsi_Asing_Persen_1'] > pivot_data['Porsi_Lokal_Persen_1']
    data_asing_dominan = pivot_data[kondisi_asing_dominan].copy()
    
    if data_asing_dominan.empty:
        print("❌ Tidak ditemukan saham dengan porsi asing > lokal")
        return
    
    # --- KATEGORISASI POLA BANDARMOLOGY ---
    
    # 1. STRONG ACCUMULATION: Asing beli kuat + Harga mungkin turun/stagnan
    kondisi_akumulasi = (
        (data_asing_dominan['Perubahan_Asing'] > 1.0) &  # Asing naik signifikan
        (data_asing_dominan['Perubahan_Lokal'] < -0.5)   # Lokal jual
    )
    saham_akumulasi = data_asing_dominan[kondisi_akumulasi].sort_values('Perubahan_Asing', ascending=False)
    
    # 2. DISTRIBUTION PHASE: Asing jual + Harga mungkin masih naik (trap)
    kondisi_distribusi = (
        (data_asing_dominan['Perubahan_Asing'] < -1.0) &  # Asing jual signifikan
        (data_asing_dominan['Perubahan_Lokal'] > 0.5)     # Lokal beli (retail masuk)
    )
    saham_distribusi = data_asing_dominan[kondisi_distribusi].sort_values('Perubahan_Asing')
    
    # 3. RETAIL FOMO: Asing jual TAPI harga naik (retail panic buying)
    kondisi_fomo = (
        (data_asing_dominan['Perubahan_Asing'] < -0.5) &  # Asing jual
        (data_asing_dominan['Perubahan_Harga'] > 5) &     # Harga naik kuat
        (data_asing_dominan['Perubahan_Lokal'] > 1.0)     # Lokal beli agresif
    )
    saham_fomo = data_asing_dominan[kondisi_fomo].sort_values('Perubahan_Harga', ascending=False)
    
    # 4. Calculate TOTAL FOREIGN INFLOW
    total_inflow = data_asing_dominan['Perubahan_Asing'].sum()
    total_nilai_inflow = (data_asing_dominan['Nilai_Asing_Miliar_2'] - data_asing_dominan['Nilai_Asing_Miliar_1']).sum()
    
    # --- TAMPILKAN HASIL ---
    
    print("\n📊 HASIL ANALISIS BANDARMOLOGY:")
    print("="*50)
    
    # Strong Accumulation
    if not saham_akumulasi.empty:
        kode_akumulasi = ", ".join(saham_akumulasi.head(5)['Code'].tolist())
        print(f"📈 STRONG ACCUMULATION: {kode_akumulasi}")
        print(f"   → Asing akumulasi {len(saham_akumulasi)} saham")
    else:
        print("📈 STRONG ACCUMULATION: - (Tidak terdeteksi)")
    
    # Distribution Phase
    if not saham_distribusi.empty:
        kode_distribusi = ", ".join(saham_distribusi.head(5)['Code'].tolist())
        print(f"⚠️  DISTRIBUTION PHASE: {kode_distribusi}")
        print(f"   → Asing distribusi {len(saham_distribusi)} saham")
    else:
        print("⚠️  DISTRIBUTION PHASE: - (Tidak terdeteksi)")
    
    # Retail FOMO
    if not saham_fomo.empty:
        kode_fomo = ", ".join(saham_fomo.head(5)['Code'].tolist())
        print(f"🎪 RETAIL FOMO: {kode_fomo}")
        print(f"   → {len(saham_fomo)} saham FOMO retail")
    else:
        print("🎪 RETAIL FOMO: - (Tidak terdeteksi)")
    
    # Foreign Inflow
    if total_inflow > 0:
        print(f"💸 FOREIGN INFLOW: +{format_angka(total_nilai_inflow, 2)}M (Bullish)")
    else:
        print(f"💸 FOREIGN OUTFLOW: {format_angka(total_nilai_inflow, 2)}M (Bearish)")
    
    print("="*50)
    
    # Tampilkan detail untuk masing-masing kategori
    if not saham_akumulasi.empty:
        print(f"\n🔍 DETAIL STRONG ACCUMULATION ({len(saham_akumulasi)} saham):")
        for _, row in saham_akumulasi.head(5).iterrows():
            print(f"   {row['Code']}: Asing ↗️ {format_angka(row['Perubahan_Asing'], 2)}% | Lokal ↘️ {format_angka(row['Perubahan_Lokal'], 2)}%")
    
    if not saham_distribusi.empty:
        print(f"\n🔍 DETAIL DISTRIBUTION PHASE ({len(saham_distribusi)} saham):")
        for _, row in saham_distribusi.head(5).iterrows():
            print(f"   {row['Code']}: Asing ↘️ {format_angka(row['Perubahan_Asing'], 2)}% | Lokal ↗️ {format_angka(row['Perubahan_Lokal'], 2)}%")
    
    if not saham_fomo.empty:
        print(f"\n🔍 DETAIL RETAIL FOMO ({len(saham_fomo)} saham):")
        for _, row in saham_fomo.head(5).iterrows():
            print(f"   {row['Code']}: Harga ↗️ {format_angka(row['Perubahan_Harga'], 2)}% | Asing ↘️ {format_angka(row['Perubahan_Asing'], 2)}%")

# --- FUNGSI ANALISIS SAHAM ASING ---

def analisis_saham_asing(df, berdasarkan='nilai'):
    """
    Menganalisis saham yang dikuasai asing (porsi asing > porsi lokal)
    
    Parameters:
    - berdasarkan: 'nilai' (berdasarkan duit) atau 'saham' (berdasarkan jumlah lembar)
    """
    
    # Ambil data terbaru untuk setiap saham
    latest_dates = df.groupby('Code')['Tanggal_Efek_DT'].max().reset_index()
    latest_data = pd.merge(latest_dates, df, on=['Code', 'Tanggal_Efek_DT'], how='left')
    
    # Filter saham yang dikuasai asing
    asing_dominan = latest_data[latest_data['Porsi_Asing_Persen'] > latest_data['Porsi_Lokal_Persen']].copy()
    
    if asing_dominan.empty:
        print("❌ Tidak ditemukan saham yang dikuasai asing")
        return
    
    # Sorting berdasarkan kriteria yang dipilih
    if berdasarkan == 'nilai':
        asing_dominan = asing_dominan.sort_values('Nilai_Asing_Miliar', ascending=False)
        kolom_tampil = 'Nilai_Asing_Miliar'
        judul_kolom = 'Nilai Asing (Miliar Rp)'
    else:  # berdasarkan saham
        asing_dominan = asing_dominan.sort_values('Total_Lembar_Asing', ascending=False)
        kolom_tampil = 'Total_Lembar_Asing'
        judul_kolom = 'Jumlah Lembar Asing'
    
    # Ambil top 20
    top_20 = asing_dominan.head(20)
    
    # --- Tampilkan Hasil ---
    print(f"\n{'='*120}")
    print(f"📊 TOP 20 SAHAM YANG DIKUASAI ASING")
    print(f"   (Berdasarkan { 'NILAI KEPEMILIKAN' if berdasarkan == 'nilai' else 'JUMLAH LEMBAR SAHAM' })")
    print(f"{'='*120}")
    
    # Header tabel
    print(f"{'No.':<4} {'Kode':<8} {'Harga':<12} {'Asing':<10} {'Lokal':<10} {'Selisih':<12} {judul_kolom:<20}")
    print(f"{'-'*120}")
    
    for i, (idx, row) in enumerate(top_20.iterrows(), 1):
        kode = row['Code']
        harga = format_angka(row['Harga'])
        porsi_asing = format_angka(row['Porsi_Asing_Persen'], 2) + '%'
        porsi_lokal = format_angka(row['Porsi_Lokal_Persen'], 2) + '%'
        selisih = format_angka(row['Porsi_Asing_Persen'] - row['Porsi_Lokal_Persen'], 2) + '%'
        
        if berdasarkan == 'nilai':
            nilai = f"Rp {format_angka(row[kolom_tampil], 2)} M"
        else:
            nilai = format_angka(row[kolom_tampil])
        
        print(f"{i:<4} {kode:<8} {harga:<12} {porsi_asing:<10} {porsi_lokal:<10} {selisih:<12} {nilai:<20}")
    
    print(f"{'='*120}")
    
    # Statistik tambahan
    total_nilai_asing = top_20['Nilai_Asing_Miliar'].sum()
    rata_porsi_asing = top_20['Porsi_Asing_Persen'].mean()
    
    print(f"\n📈 STATISTIK:")
    print(f"   • Total nilai kepemilikan asing (Top 20): Rp {format_angka(total_nilai_asing, 2)} Miliar")
    print(f"   • Rata-rata porsi asing: {format_angka(rata_porsi_asing, 2)}%")
    print(f"   • Saham dengan porsi asing tertinggi: {top_20.iloc[0]['Code']} ({format_angka(top_20.iloc[0]['Porsi_Asing_Persen'], 2)}%)")

def analisis_penurunan_lokal(df):
    """Analisis saham yang dikuasai asing DAN lokal mengalami penurunan"""
    
    # Dapatkan dua periode terakhir untuk setiap saham
    latest_dates = df.groupby('Code')['Tanggal_Efek_DT'].nlargest(2).reset_index()
    latest_dates = latest_dates.groupby('Code').head(2)
    
    # Gabungkan dengan data utama
    comparison_data = pd.merge(latest_dates[['Code', 'Tanggal_Efek_DT']], df, on=['Code', 'Tanggal_Efek_DT'], how='left')
    
    # Pastikan setiap saham memiliki 2 periode data
    saham_dengan_2_periode = comparison_data.groupby('Code').filter(lambda x: len(x) == 2)
    
    if saham_dengan_2_periode.empty:
        print("❌ Tidak cukup data untuk analisis perbandingan")
        return
    
    # Urutkan dan buat pivot
    saham_dengan_2_periode = saham_dengan_2_periode.sort_values(['Code', 'Tanggal_Efek_DT'], ascending=[True, False])
    
    # Buat kolom untuk identifikasi periode
    saham_dengan_2_periode['Periode'] = saham_dengan_2_periode.groupby('Code').cumcount() + 1
    
    # Pivot untuk membandingkan dua periode
    pivot_data = saham_dengan_2_periode.pivot_table(
        index='Code', 
        columns='Periode', 
        values=['Porsi_Lokal_Persen', 'Porsi_Asing_Persen', 'Total_Lembar_Lokal', 'Tanggal_Efek_DT']
    ).reset_index()
    
    # Flatten column names
    pivot_data.columns = [f"{col[0]}_{col[1]}" if col[1] != '' else col[0] for col in pivot_data.columns]
    
    # Hitung perubahan
    pivot_data['Perubahan_Lokal'] = pivot_data['Porsi_Lokal_Persen_2'] - pivot_data['Porsi_Lokal_Persen_1']
    pivot_data['Perubahan_Asing'] = pivot_data['Porsi_Asing_Persen_2'] - pivot_data['Porsi_Asing_Persen_1']
    
    # Filter: Saham yang dikuasai asing di periode terakhir DAN lokal turun
    kondisi_asing_dominan = pivot_data['Porsi_Asing_Persen_1'] > pivot_data['Porsi_Lokal_Persen_1']
    kondisi_lokal_turun = pivot_data['Perubahan_Lokal'] < 0
    
    hasil_analisis = pivot_data[kondisi_asing_dominan & kondisi_lokal_turun].copy()
    
    if hasil_analisis.empty:
        print("❌ Tidak ditemukan saham yang memenuhi kriteria (dikuasai asing + lokal turun)")
        return
    
    # Urutkan berdasarkan penurunan lokal terbesar
    hasil_analisis = hasil_analisis.sort_values('Perubahan_Lokal')
    
    # Ambil top 20
    top_20 = hasil_analisis.head(20)
    
    # --- Tampilkan Hasil ---
    print(f"\n{'='*100}")
    print(f"📉 TOP 20 SAHAM: DIKUASAI ASING + LOKAL TURUN")
    print(f"{'='*100}")
    
    print(f"{'No.':<4} {'Kode':<8} {'Asing':<10} {'Lokal':<10} {'Penurunan':<12} {'Trend':<10}")
    print(f"{'-'*100}")
    
    for i, (idx, row) in enumerate(top_20.iterrows(), 1):
        kode = row['Code']
        porsi_asing = format_angka(row['Porsi_Asing_Persen_1'], 2) + '%'
        porsi_lokal = format_angka(row['Porsi_Lokal_Persen_1'], 2) + '%'
        penurunan = format_perubahan(row['Perubahan_Lokal'])
        
        # Tentukan trend
        if row['Perubahan_Asing'] > 1:  # Asing naik signifikan
            trend = "ASING ↗️"
        elif row['Perubahan_Asing'] > 0:
            trend = "Asing ↑"
        else:
            trend = "Stabil"
        
        print(f"{i:<4} {kode:<8} {porsi_asing:<10} {porsi_lokal:<10} {penurunan:<12} {trend:<10}")
    
    print(f"{'='*100}")
    
    # Statistik
    rata_penurunan = top_20['Perubahan_Lokal'].mean()
    print(f"\n📊 Rata-rata penurunan kepemilikan lokal: {format_angka(rata_penurunan, 2)}%")

# --- FUNGSI DATA SAHAM LENGKAP ---

def visualize_stock_data(df, code):
    """Mencari dan menampilkan tabel ringkasan historis untuk saham tertentu."""
    
    code = code.upper().strip()
    
    # Filter data
    stock_df = df[df['Code'] == code].copy() 
    
    if stock_df.empty:
        print(f"\n=============================================")
        print(f"❌ Saham '{code}' tidak ditemukan dalam data historis.")
        print(f"=============================================\n")
        return

    # Urutkan Kronologis (Terbaru ke Terlama)
    stock_df = stock_df.sort_values(by='Tanggal_Efek_DT', ascending=False)
    
    # Kolom yang akan ditampilkan
    available_columns = []
    possible_columns = [
        'Tanggal_Efek_DT',
        'Harga',
        'Total_Saham_Tercatat', 
        'Total_Lembar_Lokal', 
        'Total_Lembar_Asing', 
        'Porsi_Lokal_Persen', 
        'Porsi_Asing_Persen'
    ]
    
    for col in possible_columns:
        if col in stock_df.columns:
            available_columns.append(col)

    # Siapkan DataFrame untuk terminal
    display_df = stock_df[available_columns].copy()

    # --- Formatting Data ---
    
    # 1. Format Tanggal
    if 'Tanggal_Efek_DT' in display_df.columns:
        display_df['Tanggal'] = display_df['Tanggal_Efek_DT'].dt.strftime('%d-%b-%Y')
        # Pindah kolom Tanggal ke depan
        cols = ['Tanggal'] + [col for col in display_df.columns if col != 'Tanggal_Efek_DT' and col != 'Tanggal']
        display_df = display_df[cols]
    
    # 2. Format Angka Volume
    for col in ['Total_Saham_Tercatat', 'Total_Lembar_Lokal', 'Total_Lembar_Asing']:
        if col in display_df.columns:
            display_df[col] = display_df[col].apply(lambda x: format_angka(x))
        
    # 3. Format Harga
    if 'Harga' in display_df.columns:
        display_df['Harga'] = display_df['Harga'].apply(lambda x: format_angka(x))
    
    # 4. Format Persentase
    for col in ['Porsi_Lokal_Persen', 'Porsi_Asing_Persen']:
        if col in display_df.columns:
            display_df[col] = display_df[col].apply(lambda x: format_angka(x, 2) + '%')

    # --- Output Terminal ---
    
    print("\n" + "=" * 120)
    print(f" 📊 RINGKASAN DATA HISTORIS SAHAM: {code}")
    print("=" * 120)
    print("Data diurutkan dari periode TERBARU ke TERLAMA.")
    print("-" * 120)
    
    # Tampilkan tabel dalam format string
    if len(display_df) > 0:
        # Set pandas display options untuk menampilkan lebih banyak kolom
        pd.set_option('display.width', 120)
        pd.set_option('display.max_columns', None)
        
        print(display_df.to_string(index=False))
        
        # Tampilkan statistik ringkasan
        print("\n" + "-" * 120)
        print("📈 STATISTIK RINGKAS:")
        
        if 'Porsi_Asing_Persen' in stock_df.columns:
            latest_foreign = stock_df.iloc[0]['Porsi_Asing_Persen']
            avg_foreign = stock_df['Porsi_Asing_Persen'].mean()
            print(f"Porsi Asing Terkini: {format_angka(latest_foreign, 2)}%")
            print(f"Rata-rata Porsi Asing: {format_angka(avg_foreign, 2)}%")
            
        if 'Harga' in stock_df.columns:
            latest_price = stock_df.iloc[0]['Harga']
            if not pd.isna(latest_price):
                print(f"Harga Terkini: Rp {format_angka(latest_price)}")
    else:
        print("Tidak ada data yang dapat ditampilkan untuk saham ini.")
    
    print("=" * 120 + "\n")

# --- MENU UTAMA ---

def tampilkan_menu_utama():
    print("\n" + "="*60)
    print("🎯 SISTEM ANALISIS KEPEMILIKAN SAHAM")
    print("="*60)
    print("1. 🔍 Cari Saham Dikuasai Asing")
    print("2. 📊 Cari Data Saham Lengkap")
    print("3. 🎯 Bandarmology Scanner (Asing Dominan)")
    print("4. 🚪 Keluar")
    print("="*60)

def tampilkan_submenu_asing():
    print("\n" + "="*50)
    print("🔍 ANALISIS SAHAM DIKUASAI ASING")
    print("="*50)
    print("1. 📈 Berdasarkan Nilai Kepemilikan (Duit)")
    print("2. 🧮 Berdasarkan Jumlah Lembar Saham")
    print("3. 📉 Saham Asing Dominan + Lokal Turun")
    print("4. ↩️ Kembali ke Menu Utama")
    print("="*50)

# --- EKSEKUSI PROGRAM UTAMA ---

if __name__ == "__main__":
    # 1. Muat dan Gabungkan semua data
    print("🔄 Memuat data...")
    full_data_df = load_and_combine_data()

    if full_data_df is not None:
        # Tampilkan info tentang data yang dimuat
        print(f"\n📋 INFO DATA:")
        print(f"Periode data: {full_data_df['Tanggal_Efek_DT'].min().strftime('%d-%b-%Y')} hingga {full_data_df['Tanggal_Efek_DT'].max().strftime('%d-%b-%Y')}")
        print(f"Jumlah saham unik: {full_data_df['Code'].nunique()}")
        print(f"Total observasi: {len(full_data_df)}")
        
        # Menu utama
        while True:
            tampilkan_menu_utama()
            pilihan = input("Pilih menu (1-4): ").strip()
            
            if pilihan == '1':
                # Sub-menu analisis saham asing
                while True:
                    tampilkan_submenu_asing()
                    sub_pilihan = input("Pilih analisis (1-4): ").strip()
                    
                    if sub_pilihan == '1':
                        analisis_saham_asing(full_data_df, berdasarkan='nilai')
                    elif sub_pilihan == '2':
                        analisis_saham_asing(full_data_df, berdasarkan='saham')
                    elif sub_pilihan == '3':
                        analisis_penurunan_lokal(full_data_df)
                    elif sub_pilihan == '4':
                        break
                    else:
                        print("❌ Pilihan tidak valid. Silakan pilih 1-4.")
            
            elif pilihan == '2':
                kode = input("Masukkan kode saham: ").strip()
                if kode:
                    visualize_stock_data(full_data_df, kode)
                else:
                    print("❌ Kode saham tidak boleh kosong.")
            
            elif pilihan == '3':
                bandarmology_scanner(full_data_df)
            
            elif pilihan == '4':
                print("👋 Terima kasih! Program diakhiri.")
                break
            
            else:
                print("❌ Pilihan tidak valid. Silakan pilih 1-4.")
    
    else:
        print("❌ Gagal memuat data. Periksa folder dan file CSV.")