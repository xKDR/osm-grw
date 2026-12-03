library(tidyverse)
library(readxl)
library(openxlsx)
library(janitor)

# Constants & File Paths
FILE_MNRE_CMIE <- "mnre_cmie_solar_cap.xlsx"
FILE_OSM <- "india_osm_solar_summary.csv"
FILE_COMBINED <- "india_solar_summary.csv"
FILE_GEM <- "gem.csv"
FILE_OUTPUT <- "mnre_cmie_solar_cap_new.xlsx"

# 1. Load original Excel file exactly as it is structured
excel_raw <- read_excel(FILE_MNRE_CMIE, sheet = 1)

# Separate the metadata/total rows to preserve exact row orientation
excel_states <- excel_raw %>% filter(!toupper(  state) %in% c("INDIA", "TOTAL"))
excel_total  <- excel_raw %>% filter(toupper(state) %in% c("INDIA", "TOTAL"))

# 2. Process external tracking data
osm_agg <- read_csv(FILE_OSM, show_col_types = FALSE) %>%
  mutate(state_match = toupper(state)) %>%
  group_by(state_match) %>%
  summarise(OSM = round(sum(capacity_gw, na.rm = TRUE), 2))

combined_agg <- read_csv(FILE_COMBINED, show_col_types = FALSE) %>%
  mutate(state_match = toupper(state)) %>%
  group_by(state_match) %>%
  summarise(`OSM+GRW` = round(sum(capacity_gw, na.rm = TRUE), 2))

gem_agg <- read_csv(FILE_GEM, show_col_types = FALSE) %>%
  clean_names() %>%
  filter(country_area == "India", status == "operating") %>%
  mutate(state_match = toupper(state_province)) %>%
  group_by(state_match) %>%
  summarise(GEM = round(sum(as.numeric(capacity_mw), na.rm = TRUE) / 1000, 2))

# 3. Match new columns to state rows without altering existing column data types
updated_states <- excel_states %>%
  mutate(state_match = toupper(state)) %>%
  left_join(gem_agg, by = "state_match") %>%
  left_join(osm_agg, by = "state_match") %>%
  left_join(combined_agg, by = "state_match") %>%
  mutate(across(c(GEM, OSM, `OSM+GRW`), ~ replace_na(., 0))) %>%
  select(-state_match)

# 4. Calculate column totals safely for the new metrics
gem_total <- sum(updated_states$GEM, na.rm = TRUE)
osm_total <- sum(updated_states$OSM, na.rm = TRUE)
com_total <- sum(updated_states$`OSM+GRW`, na.rm = TRUE)

# Append these specific totals back to the original preserved total row
updated_total <- excel_total %>%
  mutate(
    GEM = round(gem_total, 2),
    OSM = round(osm_total, 2),
    `OSM+GRW` = round(com_total, 2)
  )

# Combine sheets back together preserving layout sequence
final_sheet <- bind_rows(updated_states, updated_total)

# 5. Export structural contents back into Excel sheet layout
wb <- createWorkbook()
addWorksheet(wb, "Solar Capacity Summary")
writeData(wb, "Solar Capacity Summary", final_sheet)

# Format the trailing metric columns cleanly to 2 decimal places
num_col_indices <- which(names(final_sheet) %in% c("GEM", "OSM", "OSM+GRW"))
style_decimal <- createStyle(numFmt = "0.00")
addStyle(wb, "Solar Capacity Summary", style = style_decimal, rows = 1:(nrow(final_sheet) + 1), cols = num_col_indices, gridExpand = TRUE)

saveWorkbook(wb, FILE_OUTPUT, overwrite = TRUE)