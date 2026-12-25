
BEGIN;

CREATE EXTENSION IF NOT EXISTS postgis;


-- 1. CHARGING STATION MASTER TABLE

CREATE TABLE IF NOT EXISTS charging_stations (

    station_id BIGSERIAL PRIMARY KEY,

    station_name TEXT NOT NULL,

    operator_name TEXT,

    address TEXT,

    city VARCHAR(100),

    latitude DOUBLE PRECISION NOT NULL
        CHECK (latitude BETWEEN -90 AND 90),

    longitude DOUBLE PRECISION NOT NULL
        CHECK (longitude BETWEEN -180 AND 180),

    operational_status VARCHAR(100),

    geometry GEOMETRY(Point, 4326)
        GENERATED ALWAYS AS (
            ST_SetSRID(
                ST_MakePoint(longitude, latitude),
                4326
            )
        ) STORED,

    created_at TIMESTAMPTZ DEFAULT NOW(),

    updated_at TIMESTAMPTZ DEFAULT NOW()
);


-- 2. CROSS-SOURCE STATION MAPPING

CREATE TABLE IF NOT EXISTS station_source_mapping (

    mapping_id BIGSERIAL PRIMARY KEY,

    station_id BIGINT NOT NULL
        REFERENCES charging_stations(station_id),

    source VARCHAR(50) NOT NULL,

    source_station_id TEXT NOT NULL,

    matching_method VARCHAR(100),

    matching_confidence NUMERIC(5,4)
        CHECK (matching_confidence BETWEEN 0 AND 1),

    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE (source, source_station_id)
);


-- 3. CHARGER CONNECTORS

CREATE TABLE IF NOT EXISTS charger_connectors (

    connector_id BIGSERIAL PRIMARY KEY,

    station_id BIGINT NOT NULL
        REFERENCES charging_stations(station_id),

    connector_type VARCHAR(150) NOT NULL,

    power_kw NUMERIC(10,2)
        CHECK (power_kw >= 0),

    quantity INTEGER
        CHECK (quantity >= 0),

    current_type VARCHAR(100),

    source VARCHAR(50) NOT NULL,

    source_connector_id TEXT NOT NULL,

    UNIQUE (source, source_connector_id)
);


-- 4. CHARGER AVAILABILITY OBSERVATIONS

CREATE TABLE IF NOT EXISTS charger_availability (

    observation_id BIGSERIAL PRIMARY KEY,

    station_id BIGINT NOT NULL
        REFERENCES charging_stations(station_id),

    availability_id TEXT NOT NULL,

    connector_type VARCHAR(150) NOT NULL,

    total_connectors INTEGER
        CHECK (total_connectors >= 0),

    available INTEGER CHECK (available >= 0),

    occupied INTEGER CHECK (occupied >= 0),

    reserved INTEGER CHECK (reserved >= 0),

    unknown INTEGER CHECK (unknown >= 0),

    out_of_service INTEGER
        CHECK (out_of_service >= 0),

    occupancy_percent NUMERIC(5,2)
        CHECK (occupancy_percent BETWEEN 0 AND 100),

    charger_status VARCHAR(100),

    source VARCHAR(50) NOT NULL,

    collected_at TIMESTAMPTZ NOT NULL,

    UNIQUE (
        source,
        availability_id,
        connector_type,
        collected_at
    )
);


-- 5. TRAFFIC OBSERVATIONS

CREATE TABLE IF NOT EXISTS traffic_observations (

    traffic_id BIGSERIAL PRIMARY KEY,

    location_name VARCHAR(150) NOT NULL,

    latitude DOUBLE PRECISION NOT NULL
        CHECK (latitude BETWEEN -90 AND 90),

    longitude DOUBLE PRECISION NOT NULL
        CHECK (longitude BETWEEN -180 AND 180),

    current_speed_kmph NUMERIC(10,2),

    free_flow_speed_kmph NUMERIC(10,2),

    current_travel_time_seconds INTEGER,

    free_flow_travel_time_seconds INTEGER,

    traffic_delay_seconds INTEGER,

    congestion_percent NUMERIC(5,2)
        CHECK (congestion_percent BETWEEN 0 AND 100),

    congestion_level VARCHAR(50),

    confidence NUMERIC(5,4)
        CHECK (confidence BETWEEN 0 AND 1),

    road_closure BOOLEAN,

    functional_road_class VARCHAR(30),

    day_of_week VARCHAR(20),

    hour_of_day INTEGER
        CHECK (hour_of_day BETWEEN 0 AND 23),

    is_weekend BOOLEAN,

    geometry GEOMETRY(Point, 4326)
        GENERATED ALWAYS AS (
            ST_SetSRID(
                ST_MakePoint(longitude, latitude),
                4326
            )
        ) STORED,

    segment_geometry GEOMETRY(LineString, 4326),

    source VARCHAR(50) NOT NULL,

    collected_at TIMESTAMPTZ NOT NULL,

    UNIQUE (
        source,
        location_name,
        latitude,
        longitude,
        collected_at
    )
);


-- 6. ROUTES

CREATE TABLE IF NOT EXISTS routes (

    route_id BIGSERIAL PRIMARY KEY,

    origin VARCHAR(150) NOT NULL,

    destination VARCHAR(150) NOT NULL,

    distance_km NUMERIC(12,3)
        CHECK (distance_km >= 0),

    travel_time_minutes NUMERIC(12,3),

    traffic_delay_minutes NUMERIC(12,3),

    no_traffic_time_minutes NUMERIC(12,3),

    total_route_points INTEGER,

    departure_time TIMESTAMPTZ,

    arrival_time TIMESTAMPTZ,

    geometry GEOMETRY(LineString, 4326),

    source VARCHAR(50) NOT NULL,

    collected_at TIMESTAMPTZ NOT NULL,

    UNIQUE (
        source,
        origin,
        destination,
        collected_at
    )
);


-- 7. ROUTE ELEVATION

CREATE TABLE IF NOT EXISTS route_elevation (

    elevation_id BIGSERIAL PRIMARY KEY,

    route_id BIGINT NOT NULL
        REFERENCES routes(route_id),

    point_number INTEGER NOT NULL,

    latitude DOUBLE PRECISION NOT NULL
        CHECK (latitude BETWEEN -90 AND 90),

    longitude DOUBLE PRECISION NOT NULL
        CHECK (longitude BETWEEN -180 AND 180),

    distance_along_route_km NUMERIC(12,6),

    elevation_m NUMERIC(12,3),

    segment_distance_m NUMERIC(12,3),

    elevation_change_m NUMERIC(12,3),

    gradient_percent NUMERIC(12,3),

    terrain_type VARCHAR(100),

    elevation_gain_m NUMERIC(12,3),

    elevation_loss_m NUMERIC(12,3),

    cumulative_gain_m NUMERIC(12,3),

    cumulative_loss_m NUMERIC(12,3),

    geometry GEOMETRY(Point, 4326)
        GENERATED ALWAYS AS (
            ST_SetSRID(
                ST_MakePoint(longitude, latitude),
                4326
            )
        ) STORED,

    source VARCHAR(100),

    collected_at TIMESTAMPTZ NOT NULL,

    UNIQUE (
        route_id,
        point_number,
        collected_at
    )
);


-- 8. ROUTE CHARGING CANDIDATES

CREATE TABLE IF NOT EXISTS route_charging_candidates (

    candidate_id BIGSERIAL PRIMARY KEY,

    route_id BIGINT NOT NULL
        REFERENCES routes(route_id),

    station_id BIGINT NOT NULL
        REFERENCES charging_stations(station_id),

    distance_from_route_km NUMERIC(12,3)
        CHECK (distance_from_route_km >= 0),

    position_along_route_km NUMERIC(12,3)
        CHECK (position_along_route_km >= 0),

    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE (route_id, station_id)
);


-- 9. STATION DETOUR CALCULATIONS

CREATE TABLE IF NOT EXISTS station_detours (

    detour_id BIGSERIAL PRIMARY KEY,

    route_id BIGINT NOT NULL
        REFERENCES routes(route_id),

    station_id BIGINT NOT NULL
        REFERENCES charging_stations(station_id),

    baseline_distance_km NUMERIC(12,3),

    baseline_travel_time_minutes NUMERIC(12,3),

    distance_to_station_km NUMERIC(12,3),

    time_to_station_minutes NUMERIC(12,3),

    remaining_distance_km NUMERIC(12,3),

    total_route_distance_km NUMERIC(12,3),

    total_route_time_minutes NUMERIC(12,3),

    additional_distance_km NUMERIC(12,3),

    additional_time_minutes NUMERIC(12,3),

    estimated_additional_energy_kwh NUMERIC(12,3),

    estimated_energy_to_station_kwh NUMERIC(12,3),

    energy_assumption_kwh_per_km NUMERIC(10,4),

    traffic_delay_minutes NUMERIC(12,3),

    departure_time TIMESTAMPTZ,

    collected_at TIMESTAMPTZ NOT NULL,

    source VARCHAR(50) NOT NULL,

    UNIQUE (
        route_id,
        station_id,
        collected_at
    )
);


-- 10. EV VEHICLE PROFILES

CREATE TABLE IF NOT EXISTS vehicle_profiles (

    vehicle_id BIGSERIAL PRIMARY KEY,

    manufacturer VARCHAR(100) NOT NULL,

    model_name VARCHAR(150) NOT NULL,

    variant VARCHAR(100) NOT NULL DEFAULT 'Standard',

    usable_battery_capacity_kwh NUMERIC(10,2)
        CHECK (usable_battery_capacity_kwh > 0),

    vehicle_mass_kg NUMERIC(10,2)
        CHECK (vehicle_mass_kg > 0),

    base_consumption_kwh_per_km NUMERIC(10,4)
        CHECK (base_consumption_kwh_per_km > 0),

    max_dc_charging_kw NUMERIC(10,2),

    connector_type VARCHAR(100),

    drivetrain_efficiency NUMERIC(5,4)
        CHECK (
            drivetrain_efficiency > 0
            AND drivetrain_efficiency <= 1
        ),

    regenerative_efficiency NUMERIC(5,4)
        CHECK (
            regenerative_efficiency BETWEEN 0 AND 1
        ),

    specification_source TEXT,

    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE (
        manufacturer,
        model_name,
        variant
    )
);


-- 11. QUEUE WAITING TIME ESTIMATES

CREATE TABLE IF NOT EXISTS queue_estimates (

    queue_id BIGSERIAL PRIMARY KEY,

    station_id BIGINT NOT NULL
        REFERENCES charging_stations(station_id),

    observation_id BIGINT
        REFERENCES charger_availability(observation_id),

    connector_type VARCHAR(150),

    available_connectors INTEGER,

    occupied_connectors INTEGER,

    estimated_wait_minutes NUMERIC(12,3)
        CHECK (estimated_wait_minutes >= 0),

    lower_wait_minutes NUMERIC(12,3),

    upper_wait_minutes NUMERIC(12,3),

    estimation_method VARCHAR(150),

    confidence_level VARCHAR(50),

    estimated_at TIMESTAMPTZ DEFAULT NOW()
);


-- 12. RECOMMENDATION RESULTS

CREATE TABLE IF NOT EXISTS recommendations (

    recommendation_id BIGSERIAL PRIMARY KEY,

    recommendation_run_id UUID NOT NULL,

    route_id BIGINT NOT NULL
        REFERENCES routes(route_id),

    station_id BIGINT NOT NULL
        REFERENCES charging_stations(station_id),

    vehicle_id BIGINT NOT NULL
        REFERENCES vehicle_profiles(vehicle_id),

    detour_id BIGINT
        REFERENCES station_detours(detour_id),

    queue_id BIGINT
        REFERENCES queue_estimates(queue_id),

    current_soc_percent NUMERIC(5,2)
        CHECK (current_soc_percent BETWEEN 0 AND 100),

    estimated_arrival_soc_percent NUMERIC(7,3),

    estimated_wait_minutes NUMERIC(12,3),

    additional_travel_minutes NUMERIC(12,3),

    estimated_charging_minutes NUMERIC(12,3),

    estimated_energy_required_kwh NUMERIC(12,3),

    total_cost_score NUMERIC(14,4),

    recommendation_rank INTEGER
        CHECK (recommendation_rank > 0),

    is_reachable BOOLEAN,

    recommendation_reason TEXT,

    generated_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE (
        recommendation_run_id,
        station_id
    )
);


-- 13. PIPELINE EXECUTION LOGS

CREATE TABLE IF NOT EXISTS pipeline_execution_logs (

    execution_id BIGSERIAL PRIMARY KEY,

    pipeline_name VARCHAR(150) NOT NULL,

    started_at TIMESTAMPTZ DEFAULT NOW(),

    completed_at TIMESTAMPTZ,

    execution_status VARCHAR(30)
        CHECK (
            execution_status IN (
                'RUNNING',
                'SUCCESS',
                'FAILED',
                'PARTIAL'
            )
        ),

    records_extracted INTEGER DEFAULT 0,

    records_loaded INTEGER DEFAULT 0,

    records_rejected INTEGER DEFAULT 0,

    error_message TEXT
);


-- SPATIAL INDEXES

CREATE INDEX IF NOT EXISTS idx_station_geometry
ON charging_stations USING GIST (geometry);

CREATE INDEX IF NOT EXISTS idx_traffic_geometry
ON traffic_observations USING GIST (geometry);

CREATE INDEX IF NOT EXISTS idx_traffic_segment_geometry
ON traffic_observations USING GIST (segment_geometry);

CREATE INDEX IF NOT EXISTS idx_route_geometry
ON routes USING GIST (geometry);

CREATE INDEX IF NOT EXISTS idx_elevation_geometry
ON route_elevation USING GIST (geometry);


-- TIME-SERIES AND RELATIONAL INDEXES

CREATE INDEX IF NOT EXISTS idx_availability_station_time
ON charger_availability (
    station_id,
    collected_at DESC
);

CREATE INDEX IF NOT EXISTS idx_traffic_location_time
ON traffic_observations (
    location_name,
    collected_at DESC
);

CREATE INDEX IF NOT EXISTS idx_detour_station_time
ON station_detours (
    station_id,
    collected_at DESC
);

CREATE INDEX IF NOT EXISTS idx_elevation_route
ON route_elevation (route_id);

CREATE INDEX IF NOT EXISTS idx_source_mapping_station
ON station_source_mapping (station_id);

CREATE INDEX IF NOT EXISTS idx_connector_station
ON charger_connectors (station_id);

CREATE INDEX IF NOT EXISTS idx_candidate_station
ON route_charging_candidates (station_id);

CREATE INDEX IF NOT EXISTS idx_queue_station_time
ON queue_estimates (
    station_id,
    estimated_at DESC
);

CREATE INDEX IF NOT EXISTS idx_recommendation_route
ON recommendations (
    route_id,
    generated_at DESC
);

CREATE INDEX IF NOT EXISTS idx_pipeline_name_time
ON pipeline_execution_logs (
    pipeline_name,
    started_at DESC
);

COMMIT;
