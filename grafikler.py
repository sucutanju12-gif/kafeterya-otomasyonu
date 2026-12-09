import pandas as pd
import plotly.express as px


def en_cok_satan_urunler_grafigi(detay_df):
    """En çok ciro getiren ilk 8 ürünü yatay sütun grafiğiyle gösterir."""
    if detay_df.empty:
        return None

    urun_ozet = (
        detay_df.groupby("Ürün", as_index=False)[["Adet", "Tutar (TL)"]]
        .sum()
        .sort_values(by="Tutar (TL)", ascending=True)
        .tail(8)
    )

    fig = px.bar(
        urun_ozet,
        x="Tutar (TL)",
        y="Ürün",
        orientation="h",
        text="Adet",
        title="En Çok Ciro Getiren Ürünler (Üzerindeki Sayı: Adet)",
        color_discrete_sequence=["#9C4221"],
    )
    fig.update_traces(texttemplate="%{text} adet", textposition="outside")
    fig.update_layout(
        margin=dict(t=45, b=20, l=20, r=40),
        xaxis_title="Toplam Ciro (TL)",
        yaxis_title="",
    )
    return fig


def kategori_ciro_kar_grafigi(detay_df):
    """Kategorilere göre toplam ciro ve net kârı gruplu sütun grafiğiyle karşılaştırır."""
    if detay_df.empty:
        return None

    kat_ozet = detay_df.groupby("Kategori", as_index=False)[["Tutar (TL)", "Kâr (TL)"]].sum()
    uzun_df = kat_ozet.melt(
        id_vars="Kategori",
        value_vars=["Tutar (TL)", "Kâr (TL)"],
        var_name="Metrik",
        value_name="Değer",
    )

    fig = px.bar(
        uzun_df,
        x="Kategori",
        y="Değer",
        color="Metrik",
        barmode="group",
        title="Kategori Bazlı Ciro ve Net Kâr",
        color_discrete_map={"Tutar (TL)": "#2B6CB0", "Kâr (TL)": "#2F855A"},
    )
    fig.update_layout(
        margin=dict(t=45, b=20, l=20, r=20),
        xaxis_title="Kategori",
        yaxis_title="Tutar (TL)",
    )
    return fig


def odeme_tipi_dagilim_grafigi(siparis_df):
    """Ödeme tiplerine göre ciro dağılımını halka (donut) grafiği olarak döndürür."""
    if siparis_df.empty:
        return None

    odeme_ozet = siparis_df.groupby("Ödeme Tipi", as_index=False)["Toplam Tutar"].sum()

    fig = px.pie(
        odeme_ozet,
        values="Toplam Tutar",
        names="Ödeme Tipi",
        title="Ödeme Tipine Göre Ciro Dağılımı",
        hole=0.45,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(margin=dict(t=45, b=20, l=20, r=20), showlegend=False)
    return fig