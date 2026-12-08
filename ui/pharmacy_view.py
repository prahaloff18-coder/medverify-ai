"""Pharmacy finder and price comparison view."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import streamlit as st

from config import settings
from database import models
from database.db import get_session
from ui.theme import badge, card, safety_notice


def _get_pharmacies(
    city: str | None = None,
    chain: str | None = None,
    jan_aushadhi_only: bool = False,
    lat: float | None = None,
    lon: float | None = None,
    radius_km: float = 10.0,
) -> list[models.Pharmacy]:
    """Get pharmacies with optional filters."""
    session = get_session()
    try:
        query = session.query(models.Pharmacy)
        if city:
            query = query.filter(models.Pharmacy.city.ilike(f"%{city}%"))
        if chain:
            query = query.filter(models.Pharmacy.chain.ilike(f"%{chain}%"))
        if jan_aushadhi_only:
            query = query.filter(models.Pharmacy.jan_aushadhi == True)
        pharmacies = query.all()
        
        # Filter by distance if coordinates provided
        if lat is not None and lon is not None:
            from math import radians, cos, sin, asin, sqrt
            def haversine(lat1, lon1, lat2, lon2):
                R = 6371  # Earth radius in km
                lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
                dlat = lat2 - lat1
                dlon = lon2 - lon1
                a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
                return 2 * R * asin(sqrt(a))
            
            filtered = []
            for p in pharmacies:
                if p.latitude and p.longitude:
                    dist = haversine(lat, lon, p.latitude, p.longitude)
                    if dist <= radius_km:
                        filtered.append(p)
            return filtered
        
        return pharmacies
    finally:
        session.close()


def _get_prices_for_medicine(
    medicine_name: str,
    city: str | None = None,
    chain: str | None = None,
) -> list[tuple[models.Pharmacy, models.PharmacyPrice]]:
    """Get prices for a specific medicine across pharmacies."""
    session = get_session()
    try:
        query = session.query(models.PharmacyPrice, models.Pharmacy).join(
            models.Pharmacy, models.PharmacyPrice.pharmacy_id == models.Pharmacy.id
        ).filter(
            models.PharmacyPrice.medicine_name.ilike(f"%{medicine_name}%"),
            models.PharmacyPrice.in_stock == True,
        )
        if city:
            query = query.filter(models.Pharmacy.city.ilike(f"%{city}%"))
        if chain:
            query = query.filter(models.Pharmacy.chain.ilike(f"%{chain}%"))
        
        results = query.order_by(models.PharmacyPrice.price_inr).all()
        return [(pharmacy, price) for price, pharmacy in results]
    finally:
        session.close()


def _search_medicines(query: str) -> list[str]:
    """Search medicine names in pharmacy prices."""
    session = get_session()
    try:
        results = session.query(models.PharmacyPrice.medicine_name).filter(
            models.PharmacyPrice.medicine_name.ilike(f"%{query}%")
        ).distinct().limit(20).all()
        return [r[0] for r in results]
    finally:
        session.close()


def render_pharmacy_finder() -> None:
    """Render the pharmacy finder and price comparison page."""
    from ui.theme import hero
    
    hero(
        "Pharmacy Finder & Price Comparison",
        "Find pharmacies near you and compare medicine prices across chains.",
        eyebrow="Pharmacies"
    )
    
    tab_search, tab_nearby, tab_price = st.tabs([
        "Search Pharmacies", 
        "Nearby Pharmacies", 
        "Compare Prices"
    ])
    
    with tab_search:
        _render_pharmacy_search()
    
    with tab_nearby:
        _render_nearby_pharmacies()
    
    with tab_price:
        _render_price_comparison()
    
    safety_notice(
        "Pharmacy data is generated for demonstration purposes. Prices and availability "
        "may not reflect real-time information. Always verify with the pharmacy directly. "
        "MedVerify AI does not endorse any specific pharmacy."
    )


def _render_pharmacy_search() -> None:
    """Render pharmacy search with filters."""
    st.subheader("Search Pharmacies")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        city = st.selectbox(
            "City",
            options=["", "Mumbai", "Delhi", "Bangalore", "Hyderabad", "Chennai", 
                     "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Lucknow"],
            index=0,
            key="pharmacy_city"
        )
    with col2:
        chain = st.selectbox(
            "Chain",
            options=["", "Apollo Pharmacy", "MedPlus", "Wellness Forever", "Netmeds", 
                     "1mg", "PharmEasy", "Truemeds", "Medlife", "CareOnGo", 
                     "Myra Medicines", "Local Pharmacy", "Jan Aushadhi Kendra", 
                     "Hospital Pharmacy"],
            index=0,
            key="pharmacy_chain"
        )
    with col3:
        jan_only = st.checkbox("Jan Aushadhi only", key="pharmacy_jan_only")
    
    if st.button("Search", key="pharmacy_search_btn", width="stretch", icon=":material/search:"):
        pharmacies = _get_pharmacies(
            city=city or None,
            chain=chain or None,
            jan_aushadhi_only=jan_only,
        )
        _render_pharmacy_results(pharmacies)


def _render_nearby_pharmacies() -> None:
    """Render nearby pharmacies using geolocation."""
    st.subheader("Nearby Pharmacies")
    st.caption("Uses browser geolocation. Allow location access when prompted.")
    
    # Use streamlit's experimental location feature or manual input
    col1, col2 = st.columns(2)
    with col1:
        lat = st.number_input("Latitude", value=19.0760, format="%.6f", key="nearby_lat")
    with col2:
        lon = st.number_input("Longitude", value=72.8777, format="%.6f", key="nearby_lon")
    
    radius = st.slider("Radius (km)", 1, 50, 10, key="nearby_radius")
    
    if st.button("Find Nearby", key="nearby_btn", width="stretch", icon=":material/location_on:"):
        pharmacies = _get_pharmacies(
            lat=lat,
            lon=lon,
            radius_km=radius,
        )
        _render_pharmacy_results(pharmacies)


def _render_pharmacy_results(pharmacies: list[models.Pharmacy]) -> None:
    """Render pharmacy results as cards."""
    if not pharmacies:
        st.info("No pharmacies found matching your criteria.")
        return
    
    st.success(f"Found {len(pharmacies)} pharmacies")
    
    for pharmacy in pharmacies[:50]:  # Limit to 50 for performance
        with st.container(border=True):
            col1, col2 = st.columns([3, 1])
            with col1:
                chain_badge = ""
                if pharmacy.chain:
                    kind = "info" if pharmacy.chain in ["Apollo Pharmacy", "MedPlus", "Wellness Forever"] else "neutral"
                    if pharmacy.jan_aushadhi:
                        kind = "match"
                    chain_badge = badge(pharmacy.chain, kind)
                
                st.markdown(
                    f"<strong>{html.escape(pharmacy.name)}</strong> {chain_badge}",
                    unsafe_allow_html=True
                )
                
                address_parts = []
                if pharmacy.address:
                    address_parts.append(html.escape(pharmacy.address))
                if pharmacy.city:
                    address_parts.append(html.escape(pharmacy.city))
                if pharmacy.state:
                    address_parts.append(html.escape(pharmacy.state))
                if pharmacy.pincode:
                    address_parts.append(html.escape(pharmacy.pincode))
                if address_parts:
                    st.caption(" · ".join(address_parts))
                
                features = []
                if pharmacy.is_24h:
                    features.append(":material/access_time: 24h")
                if pharmacy.has_delivery:
                    features.append(":material/local_shipping: Delivery")
                if pharmacy.jan_aushadhi:
                    features.append(":material/verified: Jan Aushadhi")
                if features:
                    st.caption(" | ".join(features))
            
            with col2:
                if pharmacy.phone:
                    st.caption(f":material/phone: {pharmacy.phone}")
                if pharmacy.email:
                    st.caption(f":material/email: {pharmacy.email}")


def _render_price_comparison() -> None:
    """Render medicine price comparison."""
    st.subheader("Compare Medicine Prices")
    
    # Medicine search
    med_query = st.text_input(
        "Medicine name",
        placeholder="e.g., Paracetamol, Metformin, Amoxicillin",
        key="price_med_query"
    )
    
    col1, col2 = st.columns(2)
    with col1:
        price_city = st.selectbox(
            "City (optional)",
            options=["", "Mumbai", "Delhi", "Bangalore", "Hyderabad", "Chennai", 
                     "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Lucknow"],
            index=0,
            key="price_city"
        )
    with col2:
        price_chain = st.selectbox(
            "Chain (optional)",
            options=["", "Apollo Pharmacy", "MedPlus", "Wellness Forever", "Netmeds", 
                     "1mg", "PharmEasy", "Truemeds", "Medlife", "CareOnGo", 
                     "Myra Medicines", "Local Pharmacy", "Jan Aushadhi Kendra", 
                     "Hospital Pharmacy"],
            index=0,
            key="price_chain"
        )
    
    if med_query and len(med_query) >= 2:
        # Auto-suggest
        suggestions = _search_medicines(med_query)
        if suggestions:
            selected = st.selectbox(
                "Select medicine",
                options=suggestions,
                key="price_med_select"
            )
            if st.button("Compare Prices", key="compare_prices_btn", width="stretch", icon=":material/compare_arrows:"):
                _render_price_results(selected, price_city or None, price_chain or None)


def _render_price_results(
    medicine_name: str,
    city: str | None,
    chain: str | None
) -> None:
    """Render price comparison results."""
    results = _get_prices_for_medicine(medicine_name, city, chain)
    
    if not results:
        st.info(f"No prices found for {medicine_name} with the selected filters.")
        return
    
    st.success(f"Found prices at {len(results)} pharmacies for {medicine_name}")
    
    # Summary metrics
    prices = [r[1].price_inr for r in results if r[1].price_inr]
    if prices:
        col1, col2, col3 = st.columns(3)
        col1.metric("Lowest", f"₹{min(prices):.2f}")
        col2.metric("Highest", f"₹{max(prices):.2f}")
        col3.metric("Average", f"₹{sum(prices)/len(prices):.2f}")
    
    # Table
    df = pd.DataFrame([
        {
            "Pharmacy": r[0].name,
            "Chain": r[0].chain or "—",
            "City": r[0].city or "—",
            "Price (₹)": r[1].price_inr,
            "MRP (₹)": r[1].mrp_inr,
            "Discount": f"{r[1].discount_percent}%" if r[1].discount_percent else "—",
            "In Stock": "Yes" if r[1].in_stock else "No",
            "24h": "Yes" if r[0].is_24h else "No",
            "Delivery": "Yes" if r[0].has_delivery else "No",
            "Jan Aushadhi": "Yes" if r[0].jan_aushadhi else "No",
        }
        for r in results
    ])
    
    st.dataframe(
        df,
        hide_index=True,
        width="stretch",
        column_config={
            "Price (₹)": st.column_config.NumberColumn(format="₹%.2f"),
            "MRP (₹)": st.column_config.NumberColumn(format="₹%.2f"),
        }
    )


def render_pharmacy_page() -> None:
    """Entry point for the pharmacy page."""
    render_pharmacy_finder()
