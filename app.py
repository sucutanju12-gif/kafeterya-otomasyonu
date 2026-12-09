from datetime import date
import pandas as pd
import streamlit as st
from database import (
    init_db,
    urun_ekle,
    urunleri_getir,
    urun_guncelle,
    urun_sil,
    siparis_olustur,
    siparisleri_getir,
    siparis_detaylarini_getir,
    ornek_veri_yukle,
    tum_verileri_temizle,
)
from grafikler import (
    en_cok_satan_urunler_grafigi,
    kategori_ciro_kar_grafigi,
    odeme_tipi_dagilim_grafigi,
)

st.set_page_config(page_title="Kafeterya POS & Stok Yönetimi", page_icon="☕", layout="wide")

init_db()

KATEGORILER = ["Sıcak İçecek", "Soğuk İçecek", "Tatlı", "Atıştırmalık", "Diğer"]
MASALAR = ["Masa 1", "Masa 2", "Masa 3", "Masa 4", "Masa 5", "Bahçe 1", "Bahçe 2", "Paket Servis"]
ODEME_TIPLERI = ["Kredi Kartı", "Nakit", "Online / QR"]

if "sepet" not in st.session_state:
    st.session_state["sepet"] = {}  # {urun_id: adet}


def bildirim_kaydet(basarili, mesaj):
    """st.rerun() sonrasında kullanıcıya gösterilecek işlem sonucunu saklar."""
    st.session_state["bildirim"] = (basarili, mesaj)


st.title("☕ Kafeterya Otomasyonu (POS & Stok Takibi)")

if "bildirim" in st.session_state:
    durum, metin = st.session_state.pop("bildirim")
    if durum:
        st.success(metin)
    else:
        st.error(metin)

# --- VERİLERİ ÇEK ---
urunler = urunleri_getir()
siparisler = siparisleri_getir()
detaylar = siparis_detaylarini_getir()

urun_df = pd.DataFrame(
    urunler,
    columns=["ID", "Ürün Adı", "Kategori", "Fiyat (TL)", "Maliyet (TL)", "Stok", "Kritik Stok"],
)
siparis_df = pd.DataFrame(
    siparisler,
    columns=["Sipariş ID", "Masa", "Ödeme Tipi", "Toplam Tutar", "Toplam Kâr", "Tarih / Saat"],
)
detay_df = pd.DataFrame(
    detaylar,
    columns=[
        "Sipariş ID",
        "Tarih / Saat",
        "Masa",
        "Ödeme Tipi",
        "Ürün",
        "Kategori",
        "Adet",
        "Birim Fiyat",
        "Tutar (TL)",
        "Kâr (TL)",
    ],
)

# --- SOL MENÜ (DEMO VE SIFIRLAMA) ---
st.sidebar.header("⚙️ Kasa ve Veri Yönetimi")
st.sidebar.caption("Sipariş onaylandığında stoklar atomik işlemle otomatik düşer.")

if st.sidebar.button("🧪 Örnek Veri Yükle (Demo)", use_container_width=True):
    ok, msg = ornek_veri_yukle()
    bildirim_kaydet(ok, msg)
    st.rerun()

sifirla_onay = st.sidebar.checkbox("Tüm verileri silmeyi onayla")
if st.sidebar.button("🗑️ Tüm Verileri Sıfırla", use_container_width=True, disabled=not sifirla_onay):
    tum_verileri_temizle()
    st.session_state["sepet"] = {}
    bildirim_kaydet(True, "Tüm menü, stok ve satış kayıtları temizlendi.")
    st.rerun()

# --- BOŞ EKRAN KARŞILAMASI ---
if urun_df.empty and siparis_df.empty:
    st.info(
        "Kafeterya veritabanı şu an boş. **Menü & Stok** sekmesinden kendi ürünlerini ekleyebilir "
        "ya da sistemi hemen test etmek için tek tıkla örnek menü ve satış verisi yükleyebilirsin."
    )
    if st.button("🧪 Tek Tıkla Örnek Veri Yükle (Demo)", type="primary"):
        ok, msg = ornek_veri_yukle()
        bildirim_kaydet(ok, msg)
        st.rerun()

# --- KPI ÖZET KARTLARI ---
toplam_ciro = float(siparis_df["Toplam Tutar"].sum()) if not siparis_df.empty else 0.0
toplam_kar = float(siparis_df["Toplam Kâr"].sum()) if not siparis_df.empty else 0.0
kar_marji = (toplam_kar / toplam_ciro * 100) if toplam_ciro > 0 else 0.0
kritik_df = urun_df[urun_df["Stok"] <= urun_df["Kritik Stok"]] if not urun_df.empty else pd.DataFrame()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Toplam Ciro", f"{toplam_ciro:,.2f} TL")
k2.metric("Toplam Net Kâr", f"{toplam_kar:,.2f} TL")
k3.metric("Kâr Marjı", f"%{kar_marji:.1f}")
k4.metric("Sipariş / Kritik Stok", f"{len(siparis_df)} / {len(kritik_df)}")

# --- KRİTİK STOK UYARI PANELİ ---
if not kritik_df.empty:
    st.warning(f"⚠️ Kritik stok seviyesinde veya tükenmiş **{len(kritik_df)}** ürün bulunuyor!")
    with st.expander("📦 Kritik Stok Listesini Görüntüle", expanded=False):
        st.dataframe(
            kritik_df[["ID", "Ürün Adı", "Kategori", "Stok", "Kritik Stok"]],
            use_container_width=True,
            hide_index=True,
        )

st.divider()

# --- SEKMELİ YÖNETİM PANELİ ---
tab_pos, tab_stok, tab_rapor, tab_analiz = st.tabs(
    ["🧾 Kasa & Sipariş (POS)", "📦 Menü & Stok", "📑 Satış Geçmişi (Z-Raporu)", "📊 Analiz ve Grafikler"]
)

# ==================== 1. KASA & SİPARİŞ (POS) ====================
with tab_pos:
    col_menu, col_sepet = st.columns([1.15, 1])

    with col_menu:
        st.subheader("📋 Ürün Seç ve Sepete Ekle")
        stokta_olanlar = urun_df[urun_df["Stok"] > 0]

        if not stokta_olanlar.empty:
            kat_filtre = st.selectbox("Kategori Filtresi", ["Tümü"] + KATEGORILER)
            gosterilen_urunler = (
                stokta_olanlar
                if kat_filtre == "Tümü"
                else stokta_olanlar[stokta_olanlar["Kategori"] == kat_filtre]
            )

            if not gosterilen_urunler.empty:
                urun_secenek = {
                    int(row["ID"]): f"{row['Ürün Adı']} — {row['Fiyat (TL)']:,.2f} TL (Stok: {int(row['Stok'])})"
                    for _, row in gosterilen_urunler.iterrows()
                }

                secili_uid = st.selectbox(
                    "Ürün",
                    options=list(urun_secenek.keys()),
                    format_func=lambda x: urun_secenek[x],
                )
                secili_satir = gosterilen_urunler[gosterilen_urunler["ID"] == secili_uid].iloc[0]
                mevcut_stok = int(secili_satir["Stok"])
                sepetteki_adet = st.session_state["sepet"].get(secili_uid, 0)
                kalan_eklenebilir = mevcut_stok - sepetteki_adet

                if kalan_eklenebilir > 0:
                    adet = st.number_input(
                        "Adet",
                        min_value=1,
                        max_value=kalan_eklenebilir,
                        value=1,
                    )
                    if st.button("➕ Sepete Ekle", type="primary", use_container_width=True):
                        st.session_state["sepet"][secili_uid] = sepetteki_adet + int(adet)
                        st.rerun()
                else:
                    st.warning("Bu ürünün mevcut stoğunun tamamı zaten sepette.")
            else:
                st.info("Bu kategoride stokta ürün bulunmuyor.")
        else:
            st.info("Satış yapabilmek için stokta en az bir ürün bulunmalıdır.")

    with col_sepet:
        st.subheader("🛒 Aktif Adisyon (Sepet)")

        # Veritabanında silinmiş/sıfırlanmış ürün kalmışsa sepetten temizle
        gecerli_idler = set(urun_df["ID"].tolist()) if not urun_df.empty else set()
        st.session_state["sepet"] = {
            uid: adet for uid, adet in st.session_state["sepet"].items() if uid in gecerli_idler and adet > 0
        }

        if st.session_state["sepet"]:
            sepet_satirlari = []
            sepet_toplami = 0.0

            for uid, adet in st.session_state["sepet"].items():
                u = urun_df[urun_df["ID"] == uid].iloc[0]
                ara_toplam = float(u["Fiyat (TL)"]) * adet
                sepet_toplami += ara_toplam
                sepet_satirlari.append(
                    {
                        "ID": uid,
                        "Ürün": u["Ürün Adı"],
                        "Adet": adet,
                        "Birim Fiyat": float(u["Fiyat (TL)"]),
                        "Ara Toplam": ara_toplam,
                    }
                )

            sepet_df = pd.DataFrame(sepet_satirlari)
            st.dataframe(
                sepet_df[["Ürün", "Adet", "Birim Fiyat", "Ara Toplam"]],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Birim Fiyat": st.column_config.NumberColumn("Birim Fiyat", format="%.2f TL"),
                    "Ara Toplam": st.column_config.NumberColumn("Ara Toplam", format="%.2f TL"),
                },
            )

            # Sepetten tek ürün çıkarma veya sepeti boşaltma
            c_sil1, c_sil2 = st.columns([2, 1])
            cikarilacak = c_sil1.selectbox(
                "Sepetten Çıkar",
                options=list(st.session_state["sepet"].keys()),
                format_func=lambda x: urun_df[urun_df["ID"] == x].iloc[0]["Ürün Adı"],
                label_visibility="collapsed",
            )
            if c_sil2.button("Ürünü Çıkar", use_container_width=True):
                st.session_state["sepet"].pop(cikarilacak, None)
                st.rerun()

            st.markdown(f"### Toplam Tutar: `{sepet_toplami:,.2f} TL`")

            o1, o2 = st.columns(2)
            masa_no = o1.selectbox("Masa / Servis", MASALAR)
            odeme_tipi = o2.selectbox("Ödeme Tipi", ODEME_TIPLERI)

            b1, b2 = st.columns([2, 1])
            if b1.button("✅ Siparişi Onayla ve Ödeme Al", type="primary", use_container_width=True):
                sepet_listesi = [
                    {"urun_id": uid, "adet": adet}
                    for uid, adet in st.session_state["sepet"].items()
                ]
                ok, msg = siparis_olustur(masa_no, odeme_tipi, sepet_listesi)
                if ok:
                    st.session_state["sepet"] = {}
                bildirim_kaydet(ok, msg)
                st.rerun()

            if b2.button("🗑️ Sepeti Temizle", use_container_width=True):
                st.session_state["sepet"] = {}
                st.rerun()
        else:
            st.info("Sepet boş. Soldaki menüden ürün ekleyerek yeni adisyon oluşturabilirsin.")

# ==================== 2. MENÜ & STOK YÖNETİMİ ====================
with tab_stok:
    with st.expander("➕ Menüye Yeni Ürün Ekle", expanded=False):
        with st.form("urun_ekle_formu", clear_on_submit=True):
            u1, u2, u3 = st.columns(3)
            with u1:
                yeni_ad = st.text_input("Ürün Adı", placeholder="Örn: Flat White")
                yeni_kat = st.selectbox("Kategori", KATEGORILER)
            with u2:
                yeni_fiyat = st.number_input("Satış Fiyatı (TL)", min_value=1.0, step=5.0, value=90.0)
                yeni_maliyet = st.number_input("Birim Maliyet (TL)", min_value=0.0, step=5.0, value=30.0)
            with u3:
                yeni_stok = st.number_input("Başlangıç Stoğu", min_value=0, step=1, value=20)
                yeni_kritik = st.number_input("Kritik Stok Eşiği", min_value=0, step=1, value=5)

            if st.form_submit_button("Ürünü Kaydet", type="primary"):
                if not yeni_ad.strip():
                    st.error("Ürün adı boş bırakılamaz.")
                else:
                    ok, msg = urun_ekle(
                        yeni_ad, yeni_kat, float(yeni_fiyat), float(yeni_maliyet), int(yeni_stok), int(yeni_kritik)
                    )
                    bildirim_kaydet(ok, msg)
                    st.rerun()

    if not urun_df.empty:
        f1, f2 = st.columns([2, 1])
        urun_ara = f1.text_input("Ürün Ara", placeholder="Ürün adına göre filtrele...")
        sadece_kritik = f2.checkbox("Sadece kritik stoktaki ürünleri göster")

        goster_urun_df = urun_df.copy()
        goster_urun_df["Birim Kâr (TL)"] = goster_urun_df["Fiyat (TL)"] - goster_urun_df["Maliyet (TL)"]

        if urun_ara.strip():
            goster_urun_df = goster_urun_df[
                goster_urun_df["Ürün Adı"].str.contains(urun_ara.strip(), case=False, regex=False)
            ]
        if sadece_kritik:
            goster_urun_df = goster_urun_df[goster_urun_df["Stok"] <= goster_urun_df["Kritik Stok"]]

        st.dataframe(
            goster_urun_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Fiyat (TL)": st.column_config.NumberColumn("Fiyat", format="%.2f TL"),
                "Maliyet (TL)": st.column_config.NumberColumn("Maliyet", format="%.2f TL"),
                "Birim Kâr (TL)": st.column_config.NumberColumn("Birim Kâr", format="%.2f TL"),
            },
        )

        with st.expander("✏️ Fiyat / Stok Güncelle veya Ürün Sil"):
            secenek = {
                int(row["ID"]): f"#{int(row['ID'])} | {row['Ürün Adı']} (Stok: {int(row['Stok'])})"
                for _, row in urun_df.iterrows()
            }
            duzenle_id = st.selectbox(
                "Ürün Seç",
                options=list(secenek.keys()),
                format_func=lambda x: secenek[x],
            )
            mevcut = urun_df[urun_df["ID"] == duzenle_id].iloc[0]

            t_guncelle, t_sil = st.tabs(["✏️ Güncelle", "🗑️ Sil"])
            with t_guncelle:
                with st.form("urun_guncelle_formu"):
                    g1, g2 = st.columns(2)
                    g_fiyat = g1.number_input("Satış Fiyatı (TL)", min_value=1.0, step=5.0, value=float(mevcut["Fiyat (TL)"]))
                    g_maliyet = g1.number_input("Birim Maliyet (TL)", min_value=0.0, step=5.0, value=float(mevcut["Maliyet (TL)"]))
                    g_stok = g2.number_input("Güncel Stok", min_value=0, step=1, value=int(mevcut["Stok"]))
                    g_kritik = g2.number_input("Kritik Stok Eşiği", min_value=0, step=1, value=int(mevcut["Kritik Stok"]))

                    if st.form_submit_button("Değişiklikleri Kaydet", type="primary"):
                        ok, msg = urun_guncelle(duzenle_id, float(g_fiyat), float(g_maliyet), int(g_stok), int(g_kritik))
                        bildirim_kaydet(ok, msg)
                        st.rerun()

            with t_sil:
                st.warning(f"Seçili ürün silinecek: **{mevcut['Ürün Adı']}**")
                if st.button("Seçili Ürünü Sil", type="primary"):
                    ok, msg = urun_sil(duzenle_id)
                    bildirim_kaydet(ok, msg)
                    st.rerun()
    else:
        st.info("Menüde henüz ürün bulunmuyor.")

# ==================== 3. SATIŞ GEÇMİŞİ (Z-RAPORU) ====================
with tab_rapor:
    if not siparis_df.empty:
        r1, r2 = st.columns(2)
        odeme_filtre = r1.multiselect("Ödeme Tipi Filtrele", options=ODEME_TIPLERI, placeholder="Tümü")
        masa_filtre = r2.multiselect("Masa / Servis Filtrele", options=MASALAR, placeholder="Tümü")

        f_siparis = siparis_df.copy()
        f_detay = detay_df.copy()

        if odeme_filtre:
            f_siparis = f_siparis[f_siparis["Ödeme Tipi"].isin(odeme_filtre)]
            f_detay = f_detay[f_detay["Ödeme Tipi"].isin(odeme_filtre)]
        if masa_filtre:
            f_siparis = f_siparis[f_siparis["Masa"].isin(masa_filtre)]
            f_detay = f_detay[f_detay["Masa"].isin(masa_filtre)]

        st.subheader("🧾 Sipariş Özetleri")
        st.dataframe(
            f_siparis,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Sipariş ID": st.column_config.NumberColumn("ID", format="#%d", width="small"),
                "Toplam Tutar": st.column_config.NumberColumn("Toplam Tutar", format="%.2f TL"),
                "Toplam Kâr": st.column_config.NumberColumn("Toplam Kâr", format="%.2f TL"),
            },
        )

        st.subheader("🔎 Satır Bazlı Satış Detayları (JOIN)")
        st.dataframe(
            f_detay,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Sipariş ID": st.column_config.NumberColumn("Sipariş #", format="#%d", width="small"),
                "Birim Fiyat": st.column_config.NumberColumn("Birim Fiyat", format="%.2f TL"),
                "Tutar (TL)": st.column_config.NumberColumn("Tutar", format="%.2f TL"),
                "Kâr (TL)": st.column_config.NumberColumn("Kâr", format="%.2f TL"),
            },
        )

        csv_verisi = f_detay.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 Satış Detaylarını (Z-Raporu) CSV Olarak İndir",
            data=csv_verisi,
            file_name=f"kafeterya_z_raporu_{date.today()}.csv",
            mime="text/csv",
        )
    else:
        st.info("Henüz tamamlanmış bir satış kaydı bulunmuyor.")

# ==================== 4. ANALİZ VE GRAFİKLER ====================
with tab_analiz:
    if not detay_df.empty:
        g1, g2 = st.columns(2)
        with g1:
            fig_urun = en_cok_satan_urunler_grafigi(detay_df)
            if fig_urun is not None:
                st.plotly_chart(fig_urun, use_container_width=True, config={"displayModeBar": False})

        with g2:
            fig_kat = kategori_ciro_kar_grafigi(detay_df)
            if fig_kat is not None:
                st.plotly_chart(fig_kat, use_container_width=True, config={"displayModeBar": False})

        fig_odeme = odeme_tipi_dagilim_grafigi(siparis_df)
        if fig_odeme is not None:
            st.plotly_chart(fig_odeme, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Grafikleri görüntülemek için en az bir satış kaydı gereklidir.")