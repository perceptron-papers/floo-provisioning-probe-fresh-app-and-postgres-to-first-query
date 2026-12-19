"""Listed-price model for one task database. Competitor figures are
listed/documented prices read Dec 19, 2026, never measured. No accounts.
Floo figures are listed rates effective Dec 15, 2026 (getfloo.com/pricing).
"""
HOURS_MONTH = 730

# One task database that exists for 1 hour, then is deleted.
# Floo: 3-credit monthly minimum per database, prorated for part of a
# month (documented), usage counts toward it. This is the floor.
floo_1h_floor = 3 / HOURS_MONTH                      # $0.0041
# Neon Launch: 0.25 CU awake for the hour at $0.106/CU-hour (listed).
# Storage at $0.35/GB-month is negligible for 1 hour at probe size.
neon_1h = 0.25 * 0.106                              # $0.0265
# Supabase: Micro branch compute $0.01344/hour (listed), on top of the
# $25/month Pro org fee. Compute credits do not apply to branches.
supabase_1h = 0.01344                               # $0.01344 + Pro floor

# 100 task databases kept idle for a full month, 1 GB stored each.
floo_100_kept = 100 * 3                             # $300 monthly minimums
# Neon Launch: 10 branches included per project, $1.50 per extra
# branch-month (listed), storage $0.35/GB-month, idle compute scales
# to zero after 5 minutes (documented).
neon_100_kept = 90 * 1.50 + 100 * 1 * 0.35          # $170
# Supabase: every branch bills Micro compute every hour it exists.
supabase_100_kept = 25 + 100 * 0.01344 * HOURS_MONTH  # $1,006.12 incl. Pro

# Rate debit, stated plainly: Floo Postgres compute lists at
# $0.37074/CU-hour vs Neon Launch $0.106/CU-hour, and Floo storage at
# $0.627586/GiB-month vs Neon $0.35/GB-month. Floo wins on shape for
# short-lived app-plus-database tasks, not on the unit rate.
print(f"1 hour then deleted: floo floor ${floo_1h_floor:.4f}, "
      f"neon ${neon_1h:.4f}, supabase ${supabase_1h:.5f} + $25 Pro floor")
print(f"100 kept idle a month: floo ${floo_100_kept}, "
      f"neon ${neon_100_kept:.0f}, supabase ${supabase_100_kept:.2f}")
