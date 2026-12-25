
# EV Highway Intelligence

### Highway Range Anxiety & Dynamic Queue Re-Routing Engine

## 1. Project Overview and Problem Statement

EV Highway Intelligence is an end-to-end data engineering, geospatial analytics and intelligent EV journey planning platform designed to address range anxiety and charging uncertainty during long-distance electric vehicle journeys.

Electric vehicle drivers face several challenges:

- Uncertainty about remaining battery range.
- Limited visibility into charging station availability.
- Unexpected charging queues and waiting times.
- Increased energy consumption on uphill roads.
- Traffic-related battery consumption.
- Inefficient charging station detours.
- Difficulty selecting suitable charging stations.

Traditional navigation systems may identify nearby charging stations without jointly considering battery consumption, terrain, connector availability and charging duration.

Originally developed for the Pune–Mumbai highway corridor, this project has been extended to support dynamic origin and destination selection.

## 2. Proposed Solution

The platform integrates external APIs, automated ETL pipelines, geospatial databases, physics-based energy estimation and intelligent recommendation algorithms to support EV journey planning.

The system evaluates route distance, traffic conditions, terrain elevation, battery capacity, charging station reachability, connector availability and estimated charging duration to recommend suitable charging stops.

An interactive web application allows users to enter their journey details, select an EV profile, specify their current battery percentage and visualize estimated journey outcomes.

The platform also incorporates Tableau dashboards for charging infrastructure, terrain and charging optimization analysis.

## 3. Key Features

### Dynamic Journey Planning

- Dynamic origin and destination selection.
- Traffic-aware route calculation.
- Interactive route maps.
- Multiple EV vehicle profiles.
- Custom starting battery percentage.
- Estimated journey distance and travel duration.

### Charging Station Intelligence

- Charging station discovery along the selected route.
- Geospatial corridor filtering.
- Charging connector compatibility analysis.
- Provider-reported connector availability.
- Charging power analysis.
- Charging station reachability assessment.

### Battery and Energy Analytics

- Physics-based energy consumption estimation.
- Terrain-aware battery consumption.
- Uphill energy requirements.
- Regenerative braking energy recovery.
- Traffic-related energy consumption.
- Battery state-of-charge visualization.
- Battery reserve and depletion analysis.

### Intelligent Charging Recommendations

- Road-based charging station detour analysis.
- Snapshot-based queue waiting time estimation.
- Dynamic target battery percentage calculation.
- Estimated charging duration.
- Estimated journey completion time.
- Battery reserve-aware charging station ranking.
- Direct journey feasibility assessment.

### Data Engineering and Geospatial Analytics

- API-based data ingestion.
- Automated data cleaning and transformation.
- Data quality validation.
- PostgreSQL relational database.
- PostGIS spatial geometry and indexing.
- Charging station identity matching.
- Transactional ETL workflows.

### Interactive Visualization and Business Intelligence

- Battery consumption profile.
- Route elevation profile.
- Energy consumption breakdown.
- Charging station comparison.
- Queue and charging duration comparison.
- Estimated journey completion time analysis.

Three Tableau dashboards comprising 22 worksheets were developed:

1. EV Highway Intelligence Dashboard
2. Route Terrain & Energy Intelligence Dashboard
3. Smart Charging & Route Optimization Dashboard

## 4. Technology Stack

| Category | Technologies |
|---|---|
| Programming Languages | Python, TypeScript, SQL |
| Data Processing | Pandas, NumPy |
| Geospatial Processing | PostGIS, Shapely, PyProj |
| Database | PostgreSQL |
| Backend | FastAPI, Uvicorn, Pydantic |
| Frontend | React, TypeScript, Vite |
| UI Styling | Tailwind CSS |
| Interactive Maps | Leaflet, React Leaflet |
| Data Visualization | Recharts, Matplotlib |
| Business Intelligence | Tableau |
| Database Connectivity | Psycopg2, SQLAlchemy |
| Infrastructure | Docker, Docker Compose |
| Testing | Pytest, Model Validation Tests |
| Version Control | Git, GitHub |

## 5. Data Sources and ETL Pipeline

### Data Sources

| Data Source | Purpose |
|---|---|
| TomTom Routing API | Route geometry, distance and travel duration |
| TomTom Traffic API | Traffic speed and delay information |
| TomTom Search API | Location search and charging station discovery |
| TomTom EV Charging Availability API | Reported charging connector availability |
| Open Charge Map API | Charging infrastructure metadata |
| Open-Meteo Elevation API | Terrain elevation data |

### Data Extraction

Python-based ingestion modules collect:

- Charging station metadata.
- Charging connector specifications.
- Charging availability observations.
- Traffic conditions.
- Route geometry.
- Elevation measurements.

### Data Transformation

The transformation pipeline performs:

- Missing value handling.
- Duplicate record detection.
- Geographic coordinate validation.
- Data type standardization.
- Timestamp normalization.
- Charging occupancy calculation.
- Station identity matching.
- Elevation and gradient calculation.
- Route proximity analysis.
- Data quality validation.

### Data Loading

Validated datasets can be loaded into PostgreSQL and PostGIS using dedicated ETL modules.

The database supports:

- Charging stations and connectors.
- Charging availability observations.
- Traffic observations.
- Route geometries.
- Elevation measurements.
- Station source mappings.
- Charging station detours.
- Vehicle profiles.
- Queue estimates.
- Charging recommendations.

PostGIS geometry columns and GiST spatial indexes support efficient geographic analysis.

The integrated ETL workflow supports transactional validation and dry-run execution before permanent database loading.

### Data Flow

```mermaid
flowchart TD
    A[External Data APIs] --> B[Python Data Ingestion]
    B --> C[Data Cleaning and Transformation]
    C --> D[Data Quality Validation]
    D --> E[(PostgreSQL and PostGIS)]
    E --> F[Historical Analytics]
    F --> G[Tableau Dashboards]

    A --> H[Dynamic Journey Processing]
    H --> I[Energy Consumption Engine]
    H --> J[Charging Station Discovery]
    I --> K[Station Reachability Analysis]
    J --> K
    K --> L[Queue and Charging Estimation]
    L --> M[Recommendation Engine]
    M --> N[FastAPI Backend]
    E --> N
    N --> O[React Frontend]
    O --> P[Interactive Maps and Charts]
```

## 6. Energy Consumption and Recommendation Algorithms

### Vehicle Profiles

| Vehicle | Battery Capacity | Base Consumption | Maximum Charging Power |
|---|---:|---:|---:|
| Compact EV | 30 kWh | 0.13 kWh/km | 30 kW |
| Standard EV | 45 kWh | 0.16 kWh/km | 50 kW |
| Long Range EV | 75 kWh | 0.19 kWh/km | 120 kW |

All three generic vehicle profiles use a minimum battery reserve of 10%.

### Energy Consumption Model

The physics-based energy model considers distance, terrain elevation, vehicle characteristics and traffic-related energy consumption.

**Base Energy Consumption**

    Base Energy = Route Distance × Vehicle Consumption Rate

**Uphill Energy Consumption**

    Uphill Energy = (Vehicle Mass × Gravity × Elevation Gain)
                    / (3,600,000 × Drivetrain Efficiency)

**Regenerative Energy Recovery**

    Regenerative Energy = (Vehicle Mass × Gravity × Elevation Loss
                           × Regenerative Efficiency) / 3,600,000

**Traffic Energy Consumption**

    Traffic Energy = Auxiliary Power × Traffic Delay in Hours

**Total Energy Consumption**

    Total Energy = Base Energy + Uphill Energy
                   + Traffic Energy - Regenerative Energy

**Arrival Battery Percentage**

    Remaining Energy = Starting Battery Energy - Total Energy

    Arrival SOC (%) = (Remaining Energy / Battery Capacity) × 100

The system estimates battery consumption throughout the route and identifies potential reserve breach and battery depletion locations.

### Queue Waiting Time Estimation

The queue estimation engine evaluates:

- Available connectors.
- Occupied connectors.
- Reserved connectors.
- Unknown connectors.
- Out-of-service connectors.

When a compatible connector is reported available, the estimated waiting time at the observation timestamp is zero.

When compatible connectors are occupied and sufficient information is available, a residual charging session heuristic is applied:

    Estimated Waiting Time =
        Assumed Charging Session Duration / (Occupied Connectors + 1)

Unknown or insufficient availability information is preserved as unknown rather than being treated as zero waiting time.

### Charging Duration Estimation

The charging model determines the target battery percentage required to complete the remaining journey while maintaining the minimum destination reserve.

    Required Charging Energy =
        Battery Capacity × (Target SOC - Arrival SOC) / 100

    Effective Charging Power =
        min(Charger Power, Vehicle Maximum Charging Power)
        × Charging Efficiency × Taper Factor

    Charging Duration =
        (Required Charging Energy / Effective Charging Power) × 60

### Effective Waiting Time

The effective waiting time combines validated additional driving time, estimated queue waiting time and charging duration.

    Effective Waiting Time =
        Additional Driving Time + Queue Waiting Time + Charging Duration

If the required inputs or route comparison cannot be verified, effective waiting time is reported as unknown.

### Charging Station Recommendation Algorithm

The recommendation engine follows these steps:

1. Discover charging stations along the selected route.
2. Evaluate estimated battery reachability.
3. Validate road-based charging station routes.
4. Check charging connector compatibility.
5. Retrieve available connector status information.
6. Estimate queue waiting time.
7. Calculate required charging energy and duration.
8. Evaluate destination battery reserve.
9. Estimate total journey completion time.
10. Rank eligible charging stations.

    Estimated Journey Time =
        Total Driving Time + Estimated Queue Time + Charging Duration

When estimated journey times are similar, the ranking algorithm prioritizes stations with higher modeled battery reserves.

If the direct journey is estimated to be feasible, the system may display alternative charging stations without selecting a preferred charging stop.

## 7. Installation and Execution Instructions

### Prerequisites

Development environment:

- Python 3.14.2
- Node.js 24.14.0
- npm 11.9.0
- Docker 29.1.3
- Docker Compose 2.40.3
- TomTom API key
- Open Charge Map API key
- Tableau Desktop (Optional)

### Step 1: Clone the Repository

Clone the repository using its GitHub URL and navigate into the project directory.

### Step 2: Create a Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Python Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

```bash
cp .env.example .env
```

Configure the following variables in the `.env` file:

```env
OPEN_CHARGE_MAP_API_KEY=your_open_charge_map_key
TOMTOM_API_KEY=your_tomtom_key

DB_HOST=localhost
DB_PORT=5432
DB_NAME=ev_highway_db
DB_USER=postgres
DB_PASSWORD=your_database_password
```

Ensure the database credentials match the Docker Compose configuration.

Never commit actual API keys or passwords to GitHub.

### Step 5: Start PostgreSQL and PostGIS

```bash
docker compose up -d
```

Verify database connectivity:

```bash
python -m database.test_db_connection
```

Ensure the database schema in `database/schema.sql` has been initialized before using database-dependent features.

### Step 6: Start the FastAPI Backend

From the project root:

```bash
python -m uvicorn app.backend.main:app --reload --port 8000
```

Backend URL:

http://127.0.0.1:8000

### Step 7: Start the React Frontend

Open another terminal:

```bash
cd app/frontend
npm ci
npm run dev
```

Frontend URL:

http://localhost:5173

### Step 8: Build the Frontend

```bash
npm run build
```

### Step 9: Run Automated Tests

From the project root with the Python virtual environment activated:

```bash
pip install pytest
python -m pytest tests/ -q
```

### Step 10: Run the Data Pipeline

Example ingestion and transformation commands:

```bash
python -m src.ingestion.fetch_charging_stations
python -m src.transformation.clean_charging_stations
```

Integrated ETL validation:

```bash
python -m src.etl.test_integrated_etl
```

Additional datasets are required for the complete integrated ETL workflow.

Review external provider permissions before collecting, storing or redistributing API-generated datasets.

## 8. API Endpoints

The FastAPI backend provides REST API services for dynamic journey planning, charging infrastructure and analytical processing.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application status and project information |
| GET | `/health` | API and database connectivity check |
| POST | `/api/journeys/locations` | Search origin and destination locations |
| POST | `/api/journeys/route` | Calculate traffic-aware routes |
| POST | `/api/journeys/elevation` | Retrieve dynamic route elevation data |
| GET | `/api/elevation/` | Retrieve stored route elevation analytics |
| GET | `/docs` | Interactive Swagger API documentation |
| GET | `/redoc` | Alternative API documentation |

Additional API routers support:

- Complete dynamic journey planning.
- Charging station information.
- Journey recommendation updates.
- Geospatial map data.
- Analytical summaries.
- Charging station recommendations.

The complete endpoint definitions and request schemas are available through Swagger UI.

**Swagger Documentation:**

http://127.0.0.1:8000/docs

**ReDoc Documentation:**

http://127.0.0.1:8000/redoc

## 9. Model Limitations and Future Improvements

### Model Limitations

- Queue waiting times are heuristic estimates rather than measured physical queues.
- Charging availability may change before a driver reaches a station.
- Battery consumption calculations use generic vehicle profiles.
- Terrain elevation measurements may contain gradient anomalies.
- Charging duration uses simplified charging efficiency and taper assumptions.
- Charging station discovery depends on external API coverage and search limits.
- The recommendation engine primarily evaluates single-stop charging feasibility.
- Route structural validation does not guarantee globally optimal routes.
- Dynamic recommendation updates depend on provider data-use configuration.
- API access is subject to provider quotas and licensing restrictions.
- Generated datasets and Tableau workbooks are excluded from the public repository pending data-sharing permission review.

This platform is a research and portfolio prototype intended for analytical decision support rather than guaranteed real-world navigation or driving safety decisions.

### Future Improvements

- Machine learning-based charging demand forecasting.
- Arrival-time queue prediction.
- Multi-stop charging route optimization.
- Manufacturer-specific EV battery profiles.
- Weather-aware battery consumption modeling.
- Historical charging demand analysis.
- Apache Kafka-based streaming data ingestion.
- Apache Airflow-based ETL orchestration.
- Cloud-based deployment and scalable infrastructure.
- Integration with additional charging network providers.
