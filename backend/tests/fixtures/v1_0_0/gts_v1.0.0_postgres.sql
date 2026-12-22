--
-- PostgreSQL database dump
--


-- Dumped from database version 17.12 (Debian 17.12-0+deb13u1)
-- Dumped by pg_dump version 17.12 (Debian 17.12-0+deb13u1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: ai_requests; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_requests (
    user_id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    provider character varying(30) NOT NULL,
    model character varying(120) NOT NULL,
    status character varying(20) NOT NULL,
    prompt_tokens integer,
    completion_tokens integer,
    latency_ms integer,
    cost_usd numeric(28,10),
    error text,
    id uuid NOT NULL
);


--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: app_settings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.app_settings (
    user_id uuid NOT NULL,
    key character varying(80) NOT NULL,
    value json NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_logs (
    user_id uuid,
    occurred_at timestamp with time zone NOT NULL,
    category character varying(30) NOT NULL,
    action character varying(80) NOT NULL,
    entity_type character varying(60),
    entity_id character varying(60),
    before json,
    after json,
    id uuid NOT NULL
);


--
-- Name: backtest_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.backtest_runs (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    strategy_version_id uuid,
    symbol character varying(40) NOT NULL,
    timeframe character varying(5) NOT NULL,
    data_source character varying(20) NOT NULL,
    bar_count integer NOT NULL,
    config json NOT NULL,
    summary json NOT NULL,
    created_at timestamp with time zone NOT NULL,
    dataset_id uuid,
    data_class character varying(10),
    engine_version character varying(20),
    data_sha256 character varying(64),
    config_sha256 character varying(64),
    result_sha256 character varying(64)
);


--
-- Name: contract_specs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.contract_specs (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    symbol character varying(40) NOT NULL,
    account_currency character varying(10),
    contract_size numeric(28,10),
    tick_size numeric(28,10),
    tick_value numeric(28,10),
    min_volume numeric(28,10),
    volume_step numeric(28,10),
    max_volume numeric(28,10),
    leverage numeric(28,10),
    margin_rate numeric(28,10),
    spread numeric(28,10),
    commission_per_lot_side numeric(28,10),
    verification character varying(20) NOT NULL,
    source text,
    verified_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    profile character varying(60) DEFAULT 'default'::character varying NOT NULL,
    account_id uuid,
    unit character varying(10) DEFAULT 'LOT'::character varying NOT NULL,
    grams_per_unit numeric(28,10),
    purity numeric(28,10),
    tick_value_currency character varying(10),
    provider_source text,
    provider_verified_at timestamp with time zone
);


--
-- Name: fx_rates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fx_rates (
    user_id uuid NOT NULL,
    base character varying(10) NOT NULL,
    quote character varying(10) NOT NULL,
    rate numeric(28,10) NOT NULL,
    source text NOT NULL,
    origin character varying(20) NOT NULL,
    as_of timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    id uuid NOT NULL
);


--
-- Name: instruments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.instruments (
    symbol character varying(40) NOT NULL,
    name character varying(120) NOT NULL,
    market character varying(20) NOT NULL,
    category character varying(30) NOT NULL,
    quote_currency character varying(10) NOT NULL,
    base_currency character varying(10),
    "precision" integer,
    contract_size numeric(28,10),
    minimum_volume numeric(28,10),
    volume_step numeric(28,10),
    tick_size numeric(28,10),
    source_metadata json,
    id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: ledger_entries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ledger_entries (
    account_id uuid NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    entry_type character varying(20) NOT NULL,
    amount numeric(28,10) NOT NULL,
    currency character varying(10) NOT NULL,
    data_source character varying(20) NOT NULL,
    verification character varying(20) NOT NULL,
    reference character varying(120),
    payment_method character varying(60),
    provider character varying(120),
    note text,
    position_id uuid,
    id uuid NOT NULL
);


--
-- Name: market_candles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.market_candles (
    dataset_id uuid NOT NULL,
    t timestamp with time zone NOT NULL,
    o numeric(28,10) NOT NULL,
    h numeric(28,10) NOT NULL,
    l numeric(28,10) NOT NULL,
    c numeric(28,10) NOT NULL
);


--
-- Name: market_datasets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.market_datasets (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    symbol character varying(40) NOT NULL,
    timeframe character varying(5) NOT NULL,
    data_class character varying(10) NOT NULL,
    source_label text NOT NULL,
    original_filename character varying(255),
    file_sha256 character varying(64),
    data_sha256 character varying(64) NOT NULL,
    bar_count integer NOT NULL,
    first_bar timestamp with time zone NOT NULL,
    last_bar timestamp with time zone NOT NULL,
    timezone character varying(40) NOT NULL,
    validation json NOT NULL,
    created_at timestamp with time zone NOT NULL,
    verification character varying(20) DEFAULT 'NOT_APPLICABLE'::character varying NOT NULL
);


--
-- Name: market_ticks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.market_ticks (
    instrument_id uuid NOT NULL,
    provider_id character varying(60) NOT NULL,
    bid numeric(28,10),
    ask numeric(28,10),
    last_price numeric(28,10),
    volume numeric(28,10),
    event_timestamp timestamp with time zone NOT NULL,
    received_timestamp timestamp with time zone NOT NULL,
    data_quality character varying(20) NOT NULL,
    source_metadata json,
    id uuid NOT NULL
);


--
-- Name: notifications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notifications (
    user_id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    category character varying(30) NOT NULL,
    severity character varying(10) NOT NULL,
    title character varying(200) NOT NULL,
    body text,
    data json,
    read_at timestamp with time zone,
    delivered_telegram boolean NOT NULL,
    id uuid NOT NULL
);


--
-- Name: orders; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.orders (
    account_id uuid NOT NULL,
    instrument_id uuid NOT NULL,
    side character varying(4) NOT NULL,
    order_type character varying(20) NOT NULL,
    volume numeric(28,10) NOT NULL,
    requested_price numeric(28,10),
    executed_price numeric(28,10),
    stop_loss numeric(28,10),
    take_profit numeric(28,10),
    status character varying(20) NOT NULL,
    provider_order_id character varying(80),
    idempotency_key character varying(80) NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    mode character varying(10) DEFAULT 'PAPER'::character varying NOT NULL,
    symbol character varying(40),
    request_sha256 character varying(64),
    reason text,
    strategy_id uuid,
    position_id uuid,
    filled_at timestamp with time zone
);


--
-- Name: positions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.positions (
    account_id uuid NOT NULL,
    mode character varying(10) NOT NULL,
    symbol character varying(40) NOT NULL,
    side character varying(4) NOT NULL,
    volume numeric(28,10) NOT NULL,
    entry_price numeric(28,10) NOT NULL,
    stop_loss numeric(28,10),
    take_profit numeric(28,10),
    opened_at timestamp with time zone NOT NULL,
    closed_at timestamp with time zone,
    close_price numeric(28,10),
    realized_pnl numeric(28,10),
    commission numeric(28,10) NOT NULL,
    status character varying(10) NOT NULL,
    close_reason character varying(30),
    strategy_id uuid,
    note text,
    id uuid NOT NULL
);


--
-- Name: risk_configurations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.risk_configurations (
    user_id uuid NOT NULL,
    account_id uuid,
    risk_per_trade numeric(28,10),
    daily_loss_limit numeric(28,10),
    weekly_loss_limit numeric(28,10),
    monthly_loss_limit numeric(28,10),
    maximum_drawdown numeric(28,10),
    aggregate_risk_limit numeric(28,10),
    maximum_positions integer,
    maximum_leverage numeric(28,10),
    enabled boolean NOT NULL,
    confirmed_by_owner_at timestamp with time zone,
    id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    consecutive_loss_limit integer
);


--
-- Name: strategies; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.strategies (
    user_id uuid NOT NULL,
    name character varying(120) NOT NULL,
    status character varying(20) NOT NULL,
    archived boolean NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: strategy_versions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.strategy_versions (
    strategy_id uuid NOT NULL,
    version integer NOT NULL,
    source_type character varying(20) NOT NULL,
    source_code text,
    definition json NOT NULL,
    validation_status character varying(20) NOT NULL,
    execution_mode character varying(20) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    id uuid NOT NULL
);


--
-- Name: trading_accounts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.trading_accounts (
    user_id uuid NOT NULL,
    alias character varying(80) NOT NULL,
    account_type character varying(30) NOT NULL,
    broker character varying(120),
    account_number_masked character varying(40),
    currency character varying(10) NOT NULL,
    credential_ref character varying(200),
    id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    archived boolean DEFAULT false NOT NULL
);


--
-- Name: trading_signals; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.trading_signals (
    strategy_id uuid NOT NULL,
    instrument_id uuid NOT NULL,
    direction character varying(5) NOT NULL,
    entry_price numeric(28,10),
    stop_loss numeric(28,10),
    take_profit numeric(28,10),
    "timestamp" timestamp with time zone NOT NULL,
    expiration timestamp with time zone,
    confidence numeric(28,10),
    reasons json,
    validation_status character varying(20) NOT NULL,
    id uuid NOT NULL,
    strategy_version_id uuid,
    timeframe character varying(5),
    bar_time timestamp with time zone,
    data_class character varying(10)
);


--
-- Name: user_sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_sessions (
    user_id uuid NOT NULL,
    token_sha256 character varying(64) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    id uuid NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    email character varying(320) NOT NULL,
    display_name character varying(120) NOT NULL,
    locale character varying(8) NOT NULL,
    is_active boolean NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    password_hash character varying(255),
    role character varying(20) DEFAULT 'owner'::character varying NOT NULL
);


--
-- Name: walkforward_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.walkforward_runs (
    user_id uuid NOT NULL,
    created_at timestamp with time zone NOT NULL,
    strategy_version_id uuid,
    symbol character varying(40) NOT NULL,
    timeframe character varying(5) NOT NULL,
    dataset_id uuid,
    data_class character varying(10) NOT NULL,
    engine_version character varying(20) NOT NULL,
    data_sha256 character varying(64) NOT NULL,
    config_sha256 character varying(64) NOT NULL,
    result_sha256 character varying(64) NOT NULL,
    config json NOT NULL,
    result json NOT NULL,
    id uuid NOT NULL
);


--
-- Data for Name: ai_requests; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.alembic_version VALUES ('0005_v1_trading_core');


--
-- Data for Name: app_settings; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.app_settings VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', 'manual_quotes', '{"v": {"XAUUSD": {"bid": "2655.0", "ask": "2655.3", "source": "FIXTURE quote", "as_of": "2026-12-22T10:13:07.119309+00:00"}}}', '2026-12-22 10:13:07.120921+00');


--
-- Data for Name: audit_logs; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:06.950747+00', 'CONFIG', 'contract_spec.save', 'contract_spec', 'XAUUSD@default', 'null', '{"symbol": "XAUUSD", "profile": "default", "account_id": null, "exists": true, "verification": "USER_VERIFIED", "source": "FIXTURE spec (v1.0.0 upgrade test)", "verified_at": "2026-12-22T10:13:06.946696+00:00", "provider_source": null, "provider_verified_at": null, "account_currency": "USD", "tick_value_currency": null, "unit": "LOT", "unit_is_saved": true, "contract_size": "100", "tick_size": "0.01", "tick_value": "1", "min_volume": "0.01", "volume_step": "0.01", "max_volume": "50", "leverage": "100", "margin_rate": null, "spread": null, "commission_per_lot_side": null, "grams_per_unit": null, "purity": null, "cross_currency": false, "fx_rate": null, "conversion_missing": false, "missing_for_sizing": [], "missing_for_margin": []}', 'a0452bbc-ffbd-483a-9604-38f0a49b5e8d');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:06.966206+00', 'CONFIG', 'setting.save', 'app_setting', 'manual_quotes', '{"v": null}', '{"v": {"XAUUSD": {"bid": "2650.0", "ask": "2650.3", "source": "FIXTURE quote", "as_of": "2026-12-22T10:13:06.963767+00:00"}}}', '6cda25b1-60d6-4042-8995-ab677ecd9bf1');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.003225+00', 'CONFIG', 'account.create', 'trading_account', '6b56d4c1-30f5-473e-8be9-c7d43364cf3c', NULL, '{"alias": "Paper v1", "type": "PAPER"}', '071ca480-1e35-463e-8a9e-c4636034abde');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.025168+00', 'CONFIG', 'risk.draft.save', 'risk_configuration', NULL, 'null', '{"risk_per_trade": "1", "daily_loss_limit": "3", "weekly_loss_limit": "6", "monthly_loss_limit": null, "maximum_drawdown": "15", "aggregate_risk_limit": null, "maximum_positions": 3, "maximum_leverage": null, "consecutive_loss_limit": null}', '6f2aa358-5df5-4b1d-a56e-b1d0774d2ba2');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.037914+00', 'CONFIG', 'risk.confirm', 'risk_configuration', NULL, NULL, '{"risk_per_trade": "1.0000000000", "daily_loss_limit": "3.0000000000", "weekly_loss_limit": "6.0000000000", "monthly_loss_limit": "None", "maximum_drawdown": "15.0000000000", "aggregate_risk_limit": "None", "maximum_positions": "3", "maximum_leverage": "None", "consecutive_loss_limit": "None"}', '4c67a2b9-e0a3-4dfb-a9bb-5ee3263ace27');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.075738+00', 'TRADING', 'order.paper', 'order', 'c8b0c29e-b716-4d8f-8ee0-601bfd3112f4', NULL, '{"id": "c8b0c29e-b716-4d8f-8ee0-601bfd3112f4", "account_id": "6b56d4c1-30f5-473e-8be9-c7d43364cf3c", "symbol": "XAUUSD", "side": "BUY", "order_type": "MARKET", "volume": "0.1", "requested_price": null, "executed_price": "2650.3", "stop_loss": "2645", "take_profit": "2670", "status": "FILLED", "mode": "PAPER", "reason": null, "idempotency_key": "v100-order-1", "position_id": "25af6b0c-12c7-4176-b0e2-4f9839384610", "created_at": "2026-12-22T10:13:07.066601+00:00", "filled_at": "2026-12-22T10:13:07.071610+00:00"}', 'f35f66d0-b3fb-4f0e-a1ad-9855ae477cbc');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.094154+00', 'TRADING', 'order.paper', 'order', 'a271efa6-d2ca-4524-a383-081244610e43', NULL, '{"id": "a271efa6-d2ca-4524-a383-081244610e43", "account_id": "6b56d4c1-30f5-473e-8be9-c7d43364cf3c", "symbol": "XAUUSD", "side": "BUY", "order_type": "MARKET", "volume": "0.1", "requested_price": null, "executed_price": "2650.3", "stop_loss": "2645", "take_profit": "2670", "status": "FILLED", "mode": "PAPER", "reason": null, "idempotency_key": "v100-order-2", "position_id": "a23cd500-2103-467d-9d3a-287fe767875b", "created_at": "2026-12-22T10:13:07.090120+00:00", "filled_at": "2026-12-22T10:13:07.092377+00:00"}', '9047ccd9-e388-4673-87db-269424122765');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.121541+00', 'CONFIG', 'setting.save', 'app_setting', 'manual_quotes', '{"v": {"XAUUSD": {"bid": "2650.0", "ask": "2650.3", "source": "FIXTURE quote", "as_of": "2026-12-22T10:13:06.963767+00:00"}}}', '{"v": {"XAUUSD": {"bid": "2655.0", "ask": "2655.3", "source": "FIXTURE quote", "as_of": "2026-12-22T10:13:07.119309+00:00"}}}', '2a7cf355-5734-45ce-97d3-61be1c067441');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.133329+00', 'TRADING', 'position.close', 'position', 'a23cd500-2103-467d-9d3a-287fe767875b', NULL, '{"reason": "MANUAL", "price": "2655.0", "pnl": "47.0000000000"}', 'e8390225-af8e-4e96-97f3-4286c394cfaf');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.173113+00', 'CONFIG', 'strategy.version', 'strategy', 'afcb955a-aa27-47d1-a447-f58f1fd155f1', NULL, '{"version": 2, "source_type": "VISUAL", "note": null}', '30cca7a6-b55a-472e-b75d-479ed87d9b97');
INSERT INTO public.audit_logs VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.208759+00', 'CONFIG', 'dataset.create', 'market_dataset', '84508a81-8fbb-46d7-94a1-fc51fc0ef205', NULL, '{"symbol": "XAUUSD", "timeframe": "H1", "data_class": "DEMO", "data_sha256": "08a2c2c55271d0680cf35f4d3b7bfd5d6acc53d33cc234820b9889c154c1ef9e"}', 'c7d03a6d-ddf9-4090-b873-ac7fa331f7b0');


--
-- Data for Name: backtest_runs; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.backtest_runs VALUES ('b58c1d84-a4a7-4104-9e84-18528fef3141', '8916341d-2f00-41b3-b550-5dbc81453bd3', '1f6a1d19-d0c4-4204-93ab-344f7eec760a', 'XAUUSD', 'H1', 'DATASET', 600, '{"request": {"strategy_version_id": "1f6a1d19-d0c4-4204-93ab-344f7eec760a", "symbol": "XAUUSD", "timeframe": "H1", "data_source": "DATASET", "dataset_id": "84508a81-8fbb-46d7-94a1-fc51fc0ef205", "bars": 2000, "initial_capital": "100", "volume_lots": "0.01", "contract_size": "100", "tick_size": null, "tick_value": null, "leverage": null, "margin_rate": null, "use_saved_spec": false, "spec_profile": "default", "account_currency": null, "tick_value_currency": null, "fx_rate": null, "stop_out": true, "negative_balance_protection": false, "swap_long_per_lot_night": "0", "swap_short_per_lot_night": "0", "mc_method": "shuffle", "spread": "0.3", "slippage": "0", "commission_per_lot": "0", "oos_fraction": 0.3, "monte_carlo_runs": 50, "sizing": "fixed", "risk_pct": "1", "min_lot": "0.01", "lot_step": "0.01", "max_lot": "100"}, "engine_config": {"initial_capital": "100", "volume_lots": "0.01", "contract_size": "100", "spread": "0.3", "slippage": "0", "commission_per_lot": "0", "oos_fraction": 0.3, "monte_carlo_runs": 50, "seed": 7, "sizing": "fixed", "risk_pct": "1", "min_lot": "0.01", "lot_step": "0.01", "max_lot": "100", "tick_size": null, "tick_value": null, "leverage": null, "margin_rate": null, "spec_verified": false, "account_currency": null, "tick_value_currency": null, "fx_rate": null, "stop_out": true, "negative_balance_protection": false, "swap_long_per_lot_night": "0", "swap_short_per_lot_night": "0", "mc_method": "shuffle"}, "definition": {"schema_version": 1, "indicators": {"rsi": {"type": "rsi", "period": 14, "source": "close"}, "trend": {"type": "sma", "period": 200, "source": "close"}}, "entry_long": {"all": [{"op": "cross_above", "left": "rsi", "right": 30.0}, {"op": "gt", "left": "close", "right": "trend"}], "any": []}, "entry_short": null, "exit_long": {"all": [], "any": [{"op": "gt", "left": "rsi", "right": 65.0}]}, "exit_short": null, "stop_loss": {"type": "atr", "value": 1.5, "period": 14}, "take_profit": {"type": "r_multiple", "value": 1.5}, "trailing_stop": null, "exit_after_bars": null}}', '{"metrics": {"total_trades": 0, "win_rate": null, "loss_rate": null, "net_profit": "0", "profit_factor": null, "expectancy": null, "average_win": null, "average_loss": null, "average_duration_bars": null, "max_drawdown": 0.0, "sharpe_ratio": null, "sharpe_method": "log equity returns per bar, annualised; undefined after equity reaches zero", "final_equity": "100.00", "return_pct": 0.0}, "in_sample": {"total_trades": 0, "win_rate": null, "loss_rate": null, "net_profit": "0", "profit_factor": null, "expectancy": null, "average_win": null, "average_loss": null, "average_duration_bars": null}, "out_of_sample": {"total_trades": 0, "win_rate": null, "loss_rate": null, "net_profit": "0", "profit_factor": null, "expectancy": null, "average_win": null, "average_loss": null, "average_duration_bars": null}, "monte_carlo": null, "warnings": ["Ran on synthetic DEMO candles - results say nothing about real market performance.", "Contract specification UNVERIFIED: money figures depend on unconfirmed broker values.", "Only 0 trades (< 100): not statistically significant."], "data_source": "DATASET", "data_class": "DEMO", "dataset_id": "84508a81-8fbb-46d7-94a1-fc51fc0ef205", "is_demo": true, "bar_count": 600, "first_bar": "2026-01-01T00:00:00+00:00", "last_bar": "2026-01-25T23:00:00+00:00", "execution_model": "next_bar_open; stop-before-target when both touched in one bar", "contract_spec": {"source": "inline", "verification": "UNVERIFIED"}, "sizing": {"mode": "fixed", "risk_pct": null, "min_lot": "0.01", "lot_step": "0.01"}}', '2026-12-22 10:13:07.246869+00', '84508a81-8fbb-46d7-94a1-fc51fc0ef205', 'DEMO', '1.5.0', '08a2c2c55271d0680cf35f4d3b7bfd5d6acc53d33cc234820b9889c154c1ef9e', '9fdb41079ea62edd68b009668bc0629e00d335a16cb92aaac4feeb8e8d6426a9', 'aa17434ffa4dd3bbacc98b82c5f5a5bdda9abbbee82f2c29e7ce22c7ff71096c');


--
-- Data for Name: contract_specs; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.contract_specs VALUES ('e3b26406-98ac-41a3-8d9a-434fac477f1d', '8916341d-2f00-41b3-b550-5dbc81453bd3', 'XAUUSD', 'USD', 100.0000000000, 0.0100000000, 1.0000000000, 0.0100000000, 0.0100000000, 50.0000000000, 100.0000000000, NULL, NULL, NULL, 'USER_VERIFIED', 'FIXTURE spec (v1.0.0 upgrade test)', '2026-12-22 10:13:06.946696+00', '2026-12-22 10:13:06.948088+00', '2026-12-22 10:13:06.948094+00', 'default', NULL, 'LOT', NULL, NULL, NULL, NULL, NULL);


--
-- Data for Name: fx_rates; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: instruments; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.instruments VALUES ('XAUUSD', 'Gold Spot / US Dollar', 'GLOBAL', 'SPOT_GOLD', 'USD', 'XAU', NULL, NULL, NULL, NULL, NULL, '{"origin": "catalog"}', '062a4115-602f-502a-aaea-63656ee42e48', '2026-12-22 10:13:07.057165+00', '2026-12-22 10:13:07.057172+00');


--
-- Data for Name: ledger_entries; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.ledger_entries VALUES ('6b56d4c1-30f5-473e-8be9-c7d43364cf3c', '2026-12-22 10:13:07.004721+00', 'DEPOSIT', 10000.0000000000, 'USD', 'PAPER', 'UNVERIFIED', 'virtual starting balance', NULL, NULL, 'paper money - not real', NULL, 'c4a929f9-be6a-4c80-869e-282e23a4cca7');
INSERT INTO public.ledger_entries VALUES ('6b56d4c1-30f5-473e-8be9-c7d43364cf3c', '2026-12-22 10:13:07.133819+00', 'TRADE_PNL', 47.0000000000, 'USD', 'PAPER', 'UNVERIFIED', 'position a23cd500-2103-467d-9d3a-287fe767875b', NULL, NULL, NULL, 'a23cd500-2103-467d-9d3a-287fe767875b', 'eef4fd10-35a6-4d4f-b09c-b78195615e87');


--
-- Data for Name: market_candles; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 00:00:00+00', 2650.0000000000, 2666.5200000000, 2643.6200000000, 2663.4600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 01:00:00+00', 2663.4600000000, 2666.8700000000, 2657.6000000000, 2659.3100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 02:00:00+00', 2659.3100000000, 2664.7300000000, 2659.2600000000, 2663.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 03:00:00+00', 2663.0100000000, 2667.5200000000, 2656.5600000000, 2657.9100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 04:00:00+00', 2657.9100000000, 2661.9200000000, 2650.0800000000, 2650.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 05:00:00+00', 2650.7100000000, 2651.5600000000, 2644.3300000000, 2645.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 06:00:00+00', 2645.2900000000, 2646.6800000000, 2644.2300000000, 2645.6700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 07:00:00+00', 2645.6700000000, 2649.8100000000, 2638.1500000000, 2639.9100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 08:00:00+00', 2639.9100000000, 2644.7200000000, 2636.1800000000, 2641.2500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 09:00:00+00', 2641.2500000000, 2644.1700000000, 2639.1900000000, 2642.0400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 10:00:00+00', 2642.0400000000, 2650.2800000000, 2633.1400000000, 2646.4900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 11:00:00+00', 2646.4900000000, 2653.2900000000, 2634.1000000000, 2634.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 12:00:00+00', 2634.7400000000, 2639.8800000000, 2629.7700000000, 2638.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 13:00:00+00', 2638.0300000000, 2639.6200000000, 2625.9100000000, 2628.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 14:00:00+00', 2628.9400000000, 2633.0500000000, 2625.6800000000, 2631.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 15:00:00+00', 2631.0100000000, 2631.0600000000, 2616.7100000000, 2617.1000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 16:00:00+00', 2617.1000000000, 2621.1800000000, 2610.4900000000, 2610.6200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 17:00:00+00', 2610.6200000000, 2616.2400000000, 2596.3000000000, 2597.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 18:00:00+00', 2597.8100000000, 2602.0200000000, 2583.5300000000, 2586.1600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 19:00:00+00', 2586.1600000000, 2589.1200000000, 2570.8400000000, 2576.8000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 20:00:00+00', 2576.8000000000, 2577.7600000000, 2572.7500000000, 2577.3000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 21:00:00+00', 2577.3000000000, 2580.7100000000, 2567.6900000000, 2571.0600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 22:00:00+00', 2571.0600000000, 2576.1500000000, 2566.2300000000, 2571.8500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-01 23:00:00+00', 2571.8500000000, 2576.3000000000, 2568.5500000000, 2570.3900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 00:00:00+00', 2570.3900000000, 2581.9000000000, 2565.7000000000, 2577.9700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 01:00:00+00', 2577.9700000000, 2579.3100000000, 2571.4500000000, 2574.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 02:00:00+00', 2574.5700000000, 2582.6700000000, 2571.0100000000, 2577.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 03:00:00+00', 2577.7400000000, 2579.0800000000, 2574.6300000000, 2577.9500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 04:00:00+00', 2577.9500000000, 2583.4000000000, 2572.8000000000, 2579.2500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 05:00:00+00', 2579.2500000000, 2592.1400000000, 2577.4000000000, 2588.5800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 06:00:00+00', 2588.5800000000, 2593.9400000000, 2586.4800000000, 2591.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 07:00:00+00', 2591.6000000000, 2593.1400000000, 2584.6000000000, 2585.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 08:00:00+00', 2585.0300000000, 2597.7200000000, 2583.7900000000, 2596.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 09:00:00+00', 2596.6000000000, 2604.3700000000, 2594.8100000000, 2602.4500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 10:00:00+00', 2602.4500000000, 2603.6700000000, 2595.3300000000, 2597.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 11:00:00+00', 2597.5300000000, 2601.8500000000, 2594.7500000000, 2600.4500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 12:00:00+00', 2600.4500000000, 2601.7500000000, 2596.8700000000, 2600.6200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 13:00:00+00', 2600.6200000000, 2602.3700000000, 2596.9100000000, 2597.8700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 14:00:00+00', 2597.8700000000, 2603.1200000000, 2595.7200000000, 2599.7800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 15:00:00+00', 2599.7800000000, 2610.1600000000, 2597.7900000000, 2607.1400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 16:00:00+00', 2607.1400000000, 2609.7200000000, 2603.3700000000, 2604.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 17:00:00+00', 2604.2400000000, 2606.7100000000, 2603.4600000000, 2605.0900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 18:00:00+00', 2605.0900000000, 2607.3700000000, 2602.0900000000, 2603.2600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 19:00:00+00', 2603.2600000000, 2604.6800000000, 2601.9500000000, 2603.4800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 20:00:00+00', 2603.4800000000, 2614.0400000000, 2601.1200000000, 2611.1400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 21:00:00+00', 2611.1400000000, 2615.8400000000, 2610.9500000000, 2614.9800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 22:00:00+00', 2614.9800000000, 2619.3100000000, 2606.7000000000, 2609.4800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-02 23:00:00+00', 2609.4800000000, 2610.9300000000, 2596.0300000000, 2597.3600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 00:00:00+00', 2597.3600000000, 2606.2100000000, 2596.2800000000, 2603.1400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 01:00:00+00', 2603.1400000000, 2605.7600000000, 2586.2200000000, 2588.9100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 02:00:00+00', 2588.9100000000, 2589.0700000000, 2581.1900000000, 2585.9300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 03:00:00+00', 2585.9300000000, 2609.1100000000, 2581.5300000000, 2600.3600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 04:00:00+00', 2600.3600000000, 2602.2100000000, 2581.2400000000, 2583.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 05:00:00+00', 2583.6000000000, 2585.6000000000, 2568.1700000000, 2570.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 06:00:00+00', 2570.2400000000, 2573.4300000000, 2566.2600000000, 2573.4000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 07:00:00+00', 2573.4000000000, 2578.5300000000, 2563.9700000000, 2572.8900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 08:00:00+00', 2572.8900000000, 2573.9300000000, 2564.7300000000, 2565.8600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 09:00:00+00', 2565.8600000000, 2566.3300000000, 2552.4000000000, 2558.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 10:00:00+00', 2558.7600000000, 2562.5700000000, 2554.8500000000, 2557.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 11:00:00+00', 2557.2900000000, 2557.8700000000, 2555.5900000000, 2556.9300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 12:00:00+00', 2556.9300000000, 2563.0600000000, 2551.1700000000, 2562.5100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 13:00:00+00', 2562.5100000000, 2565.9200000000, 2561.0700000000, 2562.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 14:00:00+00', 2562.7400000000, 2567.1000000000, 2559.5600000000, 2560.9900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 15:00:00+00', 2560.9900000000, 2564.4200000000, 2560.1100000000, 2561.4700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 16:00:00+00', 2561.4700000000, 2562.9200000000, 2555.5500000000, 2560.3900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 17:00:00+00', 2560.3900000000, 2560.5400000000, 2547.2500000000, 2550.6500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 18:00:00+00', 2550.6500000000, 2557.2300000000, 2548.3300000000, 2555.2300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 19:00:00+00', 2555.2300000000, 2557.7200000000, 2546.2200000000, 2548.4300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 20:00:00+00', 2548.4300000000, 2551.4800000000, 2548.3800000000, 2549.7000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 21:00:00+00', 2549.7000000000, 2559.1600000000, 2546.3700000000, 2558.2300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 22:00:00+00', 2558.2300000000, 2564.8500000000, 2557.8900000000, 2562.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-03 23:00:00+00', 2562.0000000000, 2569.2500000000, 2556.3600000000, 2566.4300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 00:00:00+00', 2566.4300000000, 2572.1400000000, 2561.8200000000, 2569.4100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 01:00:00+00', 2569.4100000000, 2571.7000000000, 2564.0400000000, 2567.5100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 02:00:00+00', 2567.5100000000, 2573.5200000000, 2550.9100000000, 2552.9200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 03:00:00+00', 2552.9200000000, 2557.3800000000, 2548.4500000000, 2550.3900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 04:00:00+00', 2550.3900000000, 2553.1100000000, 2546.7800000000, 2551.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 05:00:00+00', 2551.7100000000, 2556.7200000000, 2539.6100000000, 2542.2300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 06:00:00+00', 2542.2300000000, 2551.2700000000, 2540.7100000000, 2551.1200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 07:00:00+00', 2551.1200000000, 2554.0500000000, 2543.4300000000, 2549.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 08:00:00+00', 2549.8100000000, 2552.0300000000, 2540.6700000000, 2541.2800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 09:00:00+00', 2541.2800000000, 2548.0900000000, 2540.6100000000, 2547.8400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 10:00:00+00', 2547.8400000000, 2558.1700000000, 2545.3000000000, 2554.5200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 11:00:00+00', 2554.5200000000, 2563.2500000000, 2552.2500000000, 2563.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 12:00:00+00', 2563.0100000000, 2575.5100000000, 2560.0500000000, 2573.0800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 13:00:00+00', 2573.0800000000, 2573.5800000000, 2568.4100000000, 2569.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 14:00:00+00', 2569.0500000000, 2570.4100000000, 2568.8100000000, 2570.3400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 15:00:00+00', 2570.3400000000, 2572.6300000000, 2558.4500000000, 2565.3800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 16:00:00+00', 2565.3800000000, 2569.1000000000, 2563.2700000000, 2568.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 17:00:00+00', 2568.7100000000, 2571.1900000000, 2566.4600000000, 2571.0900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 18:00:00+00', 2571.0900000000, 2572.4200000000, 2563.1100000000, 2565.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 19:00:00+00', 2565.5700000000, 2588.4700000000, 2564.4600000000, 2584.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 20:00:00+00', 2584.0000000000, 2588.0400000000, 2579.5500000000, 2585.8400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 21:00:00+00', 2585.8400000000, 2586.2900000000, 2577.1700000000, 2578.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 22:00:00+00', 2578.7400000000, 2587.3100000000, 2575.8200000000, 2586.6600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-04 23:00:00+00', 2586.6600000000, 2588.7600000000, 2579.4300000000, 2580.4300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 00:00:00+00', 2580.4300000000, 2587.3000000000, 2579.6700000000, 2585.3500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 01:00:00+00', 2585.3500000000, 2591.0400000000, 2572.8500000000, 2573.6900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 02:00:00+00', 2573.6900000000, 2573.8700000000, 2564.5200000000, 2567.7200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 03:00:00+00', 2567.7200000000, 2571.9000000000, 2565.2400000000, 2570.1200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 04:00:00+00', 2570.1200000000, 2573.4500000000, 2556.9400000000, 2560.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 05:00:00+00', 2560.0500000000, 2562.4800000000, 2555.0300000000, 2555.6400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 06:00:00+00', 2555.6400000000, 2556.9000000000, 2542.4800000000, 2546.0400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 07:00:00+00', 2546.0400000000, 2549.3900000000, 2542.1100000000, 2546.6300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 08:00:00+00', 2546.6300000000, 2548.4300000000, 2541.0500000000, 2543.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 09:00:00+00', 2543.5700000000, 2544.4100000000, 2527.1400000000, 2529.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 10:00:00+00', 2529.9400000000, 2539.3400000000, 2521.4800000000, 2534.6600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 11:00:00+00', 2534.6600000000, 2548.7700000000, 2533.7100000000, 2545.0200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 12:00:00+00', 2545.0200000000, 2549.1400000000, 2536.8100000000, 2539.3900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 13:00:00+00', 2539.3900000000, 2542.0000000000, 2531.9500000000, 2538.0700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 14:00:00+00', 2538.0700000000, 2542.7500000000, 2529.2200000000, 2533.7000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 15:00:00+00', 2533.7000000000, 2539.3300000000, 2530.7900000000, 2539.1300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 16:00:00+00', 2539.1300000000, 2548.6700000000, 2537.8700000000, 2546.2100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 17:00:00+00', 2546.2100000000, 2547.9000000000, 2540.1700000000, 2544.3700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 18:00:00+00', 2544.3700000000, 2546.7700000000, 2538.8100000000, 2542.6500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 19:00:00+00', 2542.6500000000, 2552.2800000000, 2539.4700000000, 2547.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 20:00:00+00', 2547.8800000000, 2553.3700000000, 2547.1400000000, 2551.3500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 21:00:00+00', 2551.3500000000, 2553.6900000000, 2541.1800000000, 2542.0900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 22:00:00+00', 2542.0900000000, 2558.3900000000, 2541.0600000000, 2557.2000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-05 23:00:00+00', 2557.2000000000, 2560.8800000000, 2555.8400000000, 2558.8200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 00:00:00+00', 2558.8200000000, 2562.3900000000, 2549.6300000000, 2552.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 01:00:00+00', 2552.0100000000, 2558.2700000000, 2544.8900000000, 2556.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 02:00:00+00', 2556.0500000000, 2556.7500000000, 2552.4600000000, 2555.0600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 03:00:00+00', 2555.0600000000, 2562.0800000000, 2553.4900000000, 2559.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 04:00:00+00', 2559.8800000000, 2565.1300000000, 2556.5500000000, 2563.2000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 05:00:00+00', 2563.2000000000, 2563.7500000000, 2562.1000000000, 2562.7300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 06:00:00+00', 2562.7300000000, 2571.2600000000, 2562.3100000000, 2569.3600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 07:00:00+00', 2569.3600000000, 2575.3400000000, 2566.8300000000, 2573.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 08:00:00+00', 2573.0300000000, 2573.7400000000, 2566.5700000000, 2568.4100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 09:00:00+00', 2568.4100000000, 2572.0800000000, 2562.5000000000, 2567.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 10:00:00+00', 2567.0500000000, 2583.3100000000, 2562.9400000000, 2582.6300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 11:00:00+00', 2582.6300000000, 2585.5400000000, 2576.9800000000, 2578.8300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 12:00:00+00', 2578.8300000000, 2588.4600000000, 2576.1400000000, 2587.1400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 13:00:00+00', 2587.1400000000, 2591.0800000000, 2579.8800000000, 2582.1200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 14:00:00+00', 2582.1200000000, 2587.8200000000, 2579.7500000000, 2581.8400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 15:00:00+00', 2581.8400000000, 2584.2100000000, 2576.5900000000, 2583.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 16:00:00+00', 2583.7100000000, 2587.0500000000, 2577.0100000000, 2581.8700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 17:00:00+00', 2581.8700000000, 2602.7700000000, 2579.7700000000, 2595.8700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 18:00:00+00', 2595.8700000000, 2601.9000000000, 2581.3400000000, 2583.9300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 19:00:00+00', 2583.9300000000, 2586.0300000000, 2577.7200000000, 2583.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 20:00:00+00', 2583.0000000000, 2584.4200000000, 2574.9200000000, 2583.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 21:00:00+00', 2583.0000000000, 2585.0600000000, 2579.1100000000, 2582.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 22:00:00+00', 2582.8800000000, 2584.2600000000, 2574.7500000000, 2576.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-06 23:00:00+00', 2576.0300000000, 2577.4400000000, 2568.1200000000, 2570.6500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 00:00:00+00', 2570.6500000000, 2576.7200000000, 2569.0300000000, 2575.5600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 01:00:00+00', 2575.5600000000, 2580.2600000000, 2568.4700000000, 2578.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 02:00:00+00', 2578.3300000000, 2580.2500000000, 2566.0500000000, 2568.9900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 03:00:00+00', 2568.9900000000, 2572.5900000000, 2563.9900000000, 2569.9600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 04:00:00+00', 2569.9600000000, 2572.4600000000, 2563.5300000000, 2564.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 05:00:00+00', 2564.8800000000, 2572.5000000000, 2562.3700000000, 2569.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 06:00:00+00', 2569.8100000000, 2574.9000000000, 2568.3100000000, 2574.6400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 07:00:00+00', 2574.6400000000, 2582.2900000000, 2570.9900000000, 2571.2000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 08:00:00+00', 2571.2000000000, 2574.5600000000, 2568.1700000000, 2568.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 09:00:00+00', 2568.8100000000, 2570.2200000000, 2561.1400000000, 2561.6400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 10:00:00+00', 2561.6400000000, 2563.7800000000, 2560.7900000000, 2561.6800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 11:00:00+00', 2561.6800000000, 2567.7100000000, 2547.5900000000, 2551.2500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 12:00:00+00', 2551.2500000000, 2559.8300000000, 2549.0700000000, 2559.8200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 13:00:00+00', 2559.8200000000, 2571.9800000000, 2558.3700000000, 2564.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 14:00:00+00', 2564.6000000000, 2567.4900000000, 2554.9800000000, 2557.1500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 15:00:00+00', 2557.1500000000, 2561.6900000000, 2551.0200000000, 2561.2000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 16:00:00+00', 2561.2000000000, 2562.8300000000, 2560.4700000000, 2561.9000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 17:00:00+00', 2561.9000000000, 2565.3400000000, 2552.2800000000, 2554.8600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 18:00:00+00', 2554.8600000000, 2555.8300000000, 2552.8400000000, 2554.6800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 19:00:00+00', 2554.6800000000, 2556.1500000000, 2547.7200000000, 2551.6300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 20:00:00+00', 2551.6300000000, 2567.9500000000, 2548.1700000000, 2564.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 21:00:00+00', 2564.3300000000, 2566.8800000000, 2555.0800000000, 2556.0700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 22:00:00+00', 2556.0700000000, 2565.7600000000, 2554.8600000000, 2564.1500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-07 23:00:00+00', 2564.1500000000, 2582.7400000000, 2559.3800000000, 2581.2600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 00:00:00+00', 2581.2600000000, 2588.8200000000, 2578.5700000000, 2587.7800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 01:00:00+00', 2587.7800000000, 2592.3200000000, 2584.8300000000, 2590.3700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 02:00:00+00', 2590.3700000000, 2601.9300000000, 2588.7600000000, 2601.1400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 03:00:00+00', 2601.1400000000, 2601.3800000000, 2590.6500000000, 2599.1100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 04:00:00+00', 2599.1100000000, 2603.1600000000, 2579.6200000000, 2584.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 05:00:00+00', 2584.0000000000, 2589.9900000000, 2573.3300000000, 2573.6200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 06:00:00+00', 2573.6200000000, 2583.4100000000, 2571.6900000000, 2581.2200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 07:00:00+00', 2581.2200000000, 2593.5700000000, 2578.4900000000, 2593.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 08:00:00+00', 2593.5300000000, 2606.4200000000, 2593.2000000000, 2600.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 09:00:00+00', 2600.7100000000, 2611.1000000000, 2592.8400000000, 2607.2100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 10:00:00+00', 2607.2100000000, 2609.2200000000, 2602.4200000000, 2602.9100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 11:00:00+00', 2602.9100000000, 2603.3000000000, 2599.5500000000, 2602.8700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 12:00:00+00', 2602.8700000000, 2607.9300000000, 2597.2800000000, 2606.7800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 13:00:00+00', 2606.7800000000, 2612.6200000000, 2602.0900000000, 2603.2100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 14:00:00+00', 2603.2100000000, 2605.6400000000, 2598.2100000000, 2602.4200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 15:00:00+00', 2602.4200000000, 2607.5000000000, 2601.1600000000, 2604.6100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 16:00:00+00', 2604.6100000000, 2608.9400000000, 2596.8100000000, 2608.9100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 17:00:00+00', 2608.9100000000, 2609.7500000000, 2598.6900000000, 2598.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 18:00:00+00', 2598.9400000000, 2603.4700000000, 2591.8000000000, 2593.8200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 19:00:00+00', 2593.8200000000, 2596.8800000000, 2582.2100000000, 2589.3800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 20:00:00+00', 2589.3800000000, 2592.0500000000, 2588.7000000000, 2591.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 21:00:00+00', 2591.0500000000, 2603.6200000000, 2586.9100000000, 2600.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 22:00:00+00', 2600.5700000000, 2609.8200000000, 2600.1800000000, 2607.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-08 23:00:00+00', 2607.8800000000, 2609.3600000000, 2594.7000000000, 2598.6800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 00:00:00+00', 2598.6800000000, 2600.2400000000, 2595.7200000000, 2599.9600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 01:00:00+00', 2599.9600000000, 2600.1200000000, 2582.9800000000, 2586.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 02:00:00+00', 2586.9400000000, 2587.9500000000, 2584.7400000000, 2587.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 03:00:00+00', 2587.5300000000, 2591.5700000000, 2585.7400000000, 2590.9200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 04:00:00+00', 2590.9200000000, 2595.3200000000, 2590.4600000000, 2593.5200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 05:00:00+00', 2593.5200000000, 2595.3300000000, 2591.5600000000, 2593.7500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 06:00:00+00', 2593.7500000000, 2601.2000000000, 2588.2000000000, 2600.8500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 07:00:00+00', 2600.8500000000, 2610.7400000000, 2595.9600000000, 2606.0900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 08:00:00+00', 2606.0900000000, 2607.8200000000, 2603.5800000000, 2604.5000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 09:00:00+00', 2604.5000000000, 2620.0300000000, 2600.7600000000, 2619.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 10:00:00+00', 2619.0000000000, 2625.8500000000, 2617.1000000000, 2625.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 11:00:00+00', 2625.2700000000, 2631.2100000000, 2619.6700000000, 2628.6600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 12:00:00+00', 2628.6600000000, 2637.6200000000, 2626.8900000000, 2637.4800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 13:00:00+00', 2637.4800000000, 2638.2600000000, 2632.1600000000, 2633.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 14:00:00+00', 2633.0300000000, 2638.1500000000, 2630.4200000000, 2636.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 15:00:00+00', 2636.3300000000, 2637.1100000000, 2626.0300000000, 2627.1600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 16:00:00+00', 2627.1600000000, 2627.8200000000, 2620.8300000000, 2620.9500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 17:00:00+00', 2620.9500000000, 2621.2600000000, 2607.0900000000, 2609.3500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 18:00:00+00', 2609.3500000000, 2612.7700000000, 2607.6200000000, 2607.9900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 19:00:00+00', 2607.9900000000, 2610.4500000000, 2604.3600000000, 2606.5400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 20:00:00+00', 2606.5400000000, 2609.1500000000, 2606.1400000000, 2607.4400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 21:00:00+00', 2607.4400000000, 2608.4500000000, 2597.9400000000, 2599.9000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 22:00:00+00', 2599.9000000000, 2608.7800000000, 2596.1600000000, 2608.1500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-09 23:00:00+00', 2608.1500000000, 2609.3100000000, 2602.0400000000, 2605.8500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 00:00:00+00', 2605.8500000000, 2607.9600000000, 2597.8500000000, 2601.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 01:00:00+00', 2601.2700000000, 2609.1200000000, 2594.5600000000, 2595.1000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 02:00:00+00', 2595.1000000000, 2601.5000000000, 2592.0000000000, 2599.4100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 03:00:00+00', 2599.4100000000, 2603.0000000000, 2591.3300000000, 2601.9500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 04:00:00+00', 2601.9500000000, 2605.6700000000, 2598.2900000000, 2599.9000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 05:00:00+00', 2599.9000000000, 2616.0600000000, 2596.7900000000, 2607.6900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 06:00:00+00', 2607.6900000000, 2610.7700000000, 2602.4300000000, 2604.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 07:00:00+00', 2604.9400000000, 2607.8600000000, 2590.6000000000, 2594.5500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 08:00:00+00', 2594.5500000000, 2602.9000000000, 2592.2400000000, 2600.5600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 09:00:00+00', 2600.5600000000, 2604.4100000000, 2599.5100000000, 2603.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 10:00:00+00', 2603.0000000000, 2608.9400000000, 2599.8400000000, 2602.4400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 11:00:00+00', 2602.4400000000, 2605.0000000000, 2590.7400000000, 2597.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 12:00:00+00', 2597.0100000000, 2598.7600000000, 2594.8100000000, 2594.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 13:00:00+00', 2594.9400000000, 2595.5400000000, 2589.4900000000, 2592.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 14:00:00+00', 2592.0500000000, 2599.9900000000, 2587.6800000000, 2594.2300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 15:00:00+00', 2594.2300000000, 2602.3100000000, 2592.3600000000, 2598.6800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 16:00:00+00', 2598.6800000000, 2600.6000000000, 2581.2000000000, 2583.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 17:00:00+00', 2583.7600000000, 2587.8700000000, 2571.5400000000, 2572.7900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 18:00:00+00', 2572.7900000000, 2581.9800000000, 2572.3100000000, 2581.4600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 19:00:00+00', 2581.4600000000, 2586.9800000000, 2578.6700000000, 2586.0800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 20:00:00+00', 2586.0800000000, 2592.5000000000, 2584.7000000000, 2588.5400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 21:00:00+00', 2588.5400000000, 2588.7200000000, 2583.2500000000, 2585.8600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 22:00:00+00', 2585.8600000000, 2591.1500000000, 2584.6200000000, 2589.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-10 23:00:00+00', 2589.5700000000, 2593.6600000000, 2587.2500000000, 2591.0600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 00:00:00+00', 2591.0600000000, 2599.6600000000, 2587.3500000000, 2597.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 01:00:00+00', 2597.5300000000, 2608.1300000000, 2592.2900000000, 2601.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 02:00:00+00', 2601.2900000000, 2605.8600000000, 2596.1900000000, 2597.0200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 03:00:00+00', 2597.0200000000, 2599.8000000000, 2585.6000000000, 2588.9300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 04:00:00+00', 2588.9300000000, 2599.7900000000, 2588.4700000000, 2598.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 05:00:00+00', 2598.2700000000, 2605.6000000000, 2596.7800000000, 2599.1600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 06:00:00+00', 2599.1600000000, 2612.4900000000, 2598.3500000000, 2609.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 07:00:00+00', 2609.6000000000, 2609.8900000000, 2606.6400000000, 2609.5000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 08:00:00+00', 2609.5000000000, 2616.0800000000, 2607.2700000000, 2611.6300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 09:00:00+00', 2611.6300000000, 2620.0500000000, 2607.5000000000, 2617.9200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 10:00:00+00', 2617.9200000000, 2622.6300000000, 2617.3100000000, 2620.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 11:00:00+00', 2620.2700000000, 2622.1200000000, 2613.9500000000, 2621.8600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 12:00:00+00', 2621.8600000000, 2630.5100000000, 2620.6700000000, 2630.1300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 13:00:00+00', 2630.1300000000, 2635.1600000000, 2617.4200000000, 2619.1900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 14:00:00+00', 2619.1900000000, 2621.7800000000, 2618.8700000000, 2621.5500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 15:00:00+00', 2621.5500000000, 2628.1100000000, 2616.8200000000, 2627.9900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 16:00:00+00', 2627.9900000000, 2628.9400000000, 2624.4000000000, 2626.6900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 17:00:00+00', 2626.6900000000, 2631.9700000000, 2625.6500000000, 2631.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 18:00:00+00', 2631.3300000000, 2633.7900000000, 2626.8600000000, 2629.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 19:00:00+00', 2629.3300000000, 2632.1400000000, 2619.1500000000, 2620.7800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 20:00:00+00', 2620.7800000000, 2622.7400000000, 2616.9100000000, 2617.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 21:00:00+00', 2617.7400000000, 2626.7600000000, 2616.0700000000, 2625.4300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 22:00:00+00', 2625.4300000000, 2626.6400000000, 2620.1800000000, 2624.8700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-11 23:00:00+00', 2624.8700000000, 2629.0000000000, 2616.3300000000, 2626.0400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 00:00:00+00', 2626.0400000000, 2627.8600000000, 2615.4400000000, 2617.3600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 01:00:00+00', 2617.3600000000, 2617.7600000000, 2612.1900000000, 2614.8900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 02:00:00+00', 2614.8900000000, 2618.1800000000, 2611.2100000000, 2611.4500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 03:00:00+00', 2611.4500000000, 2613.3500000000, 2606.0500000000, 2608.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 04:00:00+00', 2608.7100000000, 2609.1400000000, 2595.8100000000, 2598.0900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 05:00:00+00', 2598.0900000000, 2617.4800000000, 2596.7700000000, 2612.5200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 06:00:00+00', 2612.5200000000, 2615.1100000000, 2612.1800000000, 2614.0800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 07:00:00+00', 2614.0800000000, 2616.8000000000, 2610.7800000000, 2611.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 08:00:00+00', 2611.7600000000, 2619.1500000000, 2607.9200000000, 2616.4600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 09:00:00+00', 2616.4600000000, 2619.4700000000, 2613.2100000000, 2617.5100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 10:00:00+00', 2617.5100000000, 2618.4800000000, 2611.8900000000, 2614.4900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 11:00:00+00', 2614.4900000000, 2616.7600000000, 2605.1200000000, 2611.5400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 12:00:00+00', 2611.5400000000, 2615.2100000000, 2610.7800000000, 2610.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 13:00:00+00', 2610.8100000000, 2616.4100000000, 2604.3400000000, 2610.5600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 14:00:00+00', 2610.5600000000, 2616.9400000000, 2607.3300000000, 2613.1000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 15:00:00+00', 2613.1000000000, 2620.8500000000, 2610.5800000000, 2614.8000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 16:00:00+00', 2614.8000000000, 2618.4900000000, 2599.3100000000, 2602.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 17:00:00+00', 2602.7600000000, 2606.1000000000, 2593.5900000000, 2596.8000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 18:00:00+00', 2596.8000000000, 2607.7100000000, 2596.3500000000, 2606.5600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 19:00:00+00', 2606.5600000000, 2606.9000000000, 2594.8500000000, 2603.2000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 20:00:00+00', 2603.2000000000, 2606.0300000000, 2602.3000000000, 2603.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 21:00:00+00', 2603.6000000000, 2608.2500000000, 2598.8100000000, 2606.6200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 22:00:00+00', 2606.6200000000, 2607.0200000000, 2590.1600000000, 2591.4800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-12 23:00:00+00', 2591.4800000000, 2593.5400000000, 2587.0100000000, 2589.3700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 00:00:00+00', 2589.3700000000, 2589.9900000000, 2573.1400000000, 2574.9500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 01:00:00+00', 2574.9500000000, 2576.9600000000, 2563.8200000000, 2569.3600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 02:00:00+00', 2569.3600000000, 2571.0700000000, 2564.7100000000, 2567.3200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 03:00:00+00', 2567.3200000000, 2572.3000000000, 2560.8400000000, 2569.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 04:00:00+00', 2569.8100000000, 2572.1600000000, 2560.7800000000, 2562.7300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 05:00:00+00', 2562.7300000000, 2563.8700000000, 2548.3900000000, 2554.4700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 06:00:00+00', 2554.4700000000, 2560.9500000000, 2551.7800000000, 2559.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 07:00:00+00', 2559.0100000000, 2568.7300000000, 2552.2700000000, 2561.5000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 08:00:00+00', 2561.5000000000, 2563.5800000000, 2551.0700000000, 2555.0700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 09:00:00+00', 2555.0700000000, 2556.9000000000, 2550.2400000000, 2550.6500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 10:00:00+00', 2550.6500000000, 2562.7300000000, 2548.7600000000, 2560.7900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 11:00:00+00', 2560.7900000000, 2563.1500000000, 2551.0600000000, 2552.1300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 12:00:00+00', 2552.1300000000, 2564.0900000000, 2551.0700000000, 2559.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 13:00:00+00', 2559.3300000000, 2565.7700000000, 2556.8100000000, 2558.4300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 14:00:00+00', 2558.4300000000, 2561.9600000000, 2550.9300000000, 2555.2100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 15:00:00+00', 2555.2100000000, 2558.8600000000, 2551.8800000000, 2558.8600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 16:00:00+00', 2558.8600000000, 2561.6300000000, 2556.1900000000, 2557.1000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 17:00:00+00', 2557.1000000000, 2557.2000000000, 2546.6000000000, 2551.9300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 18:00:00+00', 2551.9300000000, 2560.2800000000, 2547.4100000000, 2556.4000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 19:00:00+00', 2556.4000000000, 2562.9600000000, 2552.3500000000, 2557.1400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 20:00:00+00', 2557.1400000000, 2559.7300000000, 2546.0500000000, 2547.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 21:00:00+00', 2547.5700000000, 2549.3100000000, 2539.4100000000, 2544.6200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 22:00:00+00', 2544.6200000000, 2550.6800000000, 2542.3600000000, 2543.5200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-13 23:00:00+00', 2543.5200000000, 2544.6500000000, 2533.4700000000, 2538.5900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 00:00:00+00', 2538.5900000000, 2547.4500000000, 2536.1900000000, 2545.4300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 01:00:00+00', 2545.4300000000, 2549.2600000000, 2533.9300000000, 2537.5800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 02:00:00+00', 2537.5800000000, 2548.8900000000, 2532.3500000000, 2547.6700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 03:00:00+00', 2547.6700000000, 2553.1800000000, 2544.0100000000, 2546.2600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 04:00:00+00', 2546.2600000000, 2553.3600000000, 2541.6600000000, 2543.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 05:00:00+00', 2543.8800000000, 2549.9300000000, 2540.9000000000, 2549.3900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 06:00:00+00', 2549.3900000000, 2549.6900000000, 2543.0000000000, 2547.6800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 07:00:00+00', 2547.6800000000, 2554.1000000000, 2546.8600000000, 2548.6600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 08:00:00+00', 2548.6600000000, 2551.5100000000, 2544.0700000000, 2550.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 09:00:00+00', 2550.2900000000, 2556.6200000000, 2549.0600000000, 2555.7500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 10:00:00+00', 2555.7500000000, 2559.8400000000, 2548.1700000000, 2550.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 11:00:00+00', 2550.2900000000, 2553.5100000000, 2545.6800000000, 2551.7300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 12:00:00+00', 2551.7300000000, 2554.7700000000, 2548.6000000000, 2553.1900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 13:00:00+00', 2553.1900000000, 2555.9000000000, 2549.8100000000, 2553.3900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 14:00:00+00', 2553.3900000000, 2558.2000000000, 2548.5600000000, 2548.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 15:00:00+00', 2548.7400000000, 2551.7200000000, 2539.5700000000, 2541.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 16:00:00+00', 2541.5700000000, 2543.3700000000, 2541.4000000000, 2542.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 17:00:00+00', 2542.2900000000, 2545.9800000000, 2536.0200000000, 2536.9200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 18:00:00+00', 2536.9200000000, 2536.9500000000, 2531.8900000000, 2535.7300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 19:00:00+00', 2535.7300000000, 2543.1700000000, 2532.6000000000, 2533.8500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 20:00:00+00', 2533.8500000000, 2537.0800000000, 2527.6900000000, 2530.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 21:00:00+00', 2530.0000000000, 2533.2800000000, 2518.6200000000, 2520.6400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 22:00:00+00', 2520.6400000000, 2523.5800000000, 2511.7700000000, 2516.7500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-14 23:00:00+00', 2516.7500000000, 2517.8600000000, 2515.6100000000, 2515.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 00:00:00+00', 2515.9400000000, 2517.5700000000, 2505.8900000000, 2506.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 01:00:00+00', 2506.6000000000, 2506.9500000000, 2494.7900000000, 2499.8200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 02:00:00+00', 2499.8200000000, 2499.8500000000, 2494.6300000000, 2495.0800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 03:00:00+00', 2495.0800000000, 2499.4100000000, 2493.0600000000, 2498.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 04:00:00+00', 2498.8800000000, 2499.3000000000, 2491.6200000000, 2493.5000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 05:00:00+00', 2493.5000000000, 2497.8300000000, 2487.1800000000, 2491.5200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 06:00:00+00', 2491.5200000000, 2493.4500000000, 2485.5300000000, 2487.8200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 07:00:00+00', 2487.8200000000, 2492.4200000000, 2481.3400000000, 2483.8700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 08:00:00+00', 2483.8700000000, 2491.1000000000, 2473.8800000000, 2475.0700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 09:00:00+00', 2475.0700000000, 2477.2400000000, 2462.9100000000, 2465.1600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 10:00:00+00', 2465.1600000000, 2469.4000000000, 2463.4100000000, 2465.6600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 11:00:00+00', 2465.6600000000, 2472.3700000000, 2462.4500000000, 2472.0600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 12:00:00+00', 2472.0600000000, 2473.5700000000, 2460.0000000000, 2464.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 13:00:00+00', 2464.8800000000, 2468.6900000000, 2459.0700000000, 2459.8300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 14:00:00+00', 2459.8300000000, 2462.3500000000, 2455.7600000000, 2456.2100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 15:00:00+00', 2456.2100000000, 2461.9900000000, 2455.8900000000, 2459.4600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 16:00:00+00', 2459.4600000000, 2464.8100000000, 2445.8500000000, 2447.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 17:00:00+00', 2447.0100000000, 2453.3800000000, 2440.4000000000, 2450.0900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 18:00:00+00', 2450.0900000000, 2452.5800000000, 2441.6100000000, 2443.5900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 19:00:00+00', 2443.5900000000, 2448.3600000000, 2435.4300000000, 2442.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 20:00:00+00', 2442.0500000000, 2442.4100000000, 2438.0700000000, 2438.9200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 21:00:00+00', 2438.9200000000, 2452.5200000000, 2437.7500000000, 2448.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 22:00:00+00', 2448.8800000000, 2453.4600000000, 2445.6000000000, 2450.5900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-15 23:00:00+00', 2450.5900000000, 2451.4200000000, 2448.2500000000, 2449.0700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 00:00:00+00', 2449.0700000000, 2451.4600000000, 2429.6700000000, 2433.6400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 01:00:00+00', 2433.6400000000, 2440.1200000000, 2431.4700000000, 2437.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 02:00:00+00', 2437.5300000000, 2440.5100000000, 2420.6100000000, 2424.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 03:00:00+00', 2424.7100000000, 2432.2200000000, 2423.1800000000, 2430.7500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 04:00:00+00', 2430.7500000000, 2433.0100000000, 2427.1900000000, 2431.1600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 05:00:00+00', 2431.1600000000, 2436.1500000000, 2430.2300000000, 2435.4200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 06:00:00+00', 2435.4200000000, 2442.2200000000, 2427.4600000000, 2431.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 07:00:00+00', 2431.2700000000, 2433.0700000000, 2424.8600000000, 2426.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 08:00:00+00', 2426.7600000000, 2429.1500000000, 2420.7100000000, 2420.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 09:00:00+00', 2420.7400000000, 2429.9700000000, 2418.4300000000, 2429.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 10:00:00+00', 2429.8100000000, 2438.9700000000, 2427.8200000000, 2435.6300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 11:00:00+00', 2435.6300000000, 2437.9600000000, 2433.9300000000, 2435.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 12:00:00+00', 2435.3300000000, 2435.6700000000, 2428.9300000000, 2432.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 13:00:00+00', 2432.8100000000, 2435.9900000000, 2430.3500000000, 2435.1900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 14:00:00+00', 2435.1900000000, 2436.6400000000, 2423.4600000000, 2424.3400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 15:00:00+00', 2424.3400000000, 2428.5400000000, 2424.0800000000, 2428.1500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 16:00:00+00', 2428.1500000000, 2431.2800000000, 2424.5000000000, 2430.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 17:00:00+00', 2430.7100000000, 2431.5600000000, 2420.2800000000, 2423.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 18:00:00+00', 2423.2900000000, 2428.9500000000, 2416.2900000000, 2417.9600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 19:00:00+00', 2417.9600000000, 2425.9400000000, 2416.6100000000, 2424.0600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 20:00:00+00', 2424.0600000000, 2434.6600000000, 2421.0400000000, 2432.4700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 21:00:00+00', 2432.4700000000, 2435.6100000000, 2424.7400000000, 2426.6700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 22:00:00+00', 2426.6700000000, 2429.1900000000, 2421.1100000000, 2427.6300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-16 23:00:00+00', 2427.6300000000, 2437.6600000000, 2427.5100000000, 2435.9800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 00:00:00+00', 2435.9800000000, 2436.8900000000, 2433.3000000000, 2436.4500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 01:00:00+00', 2436.4500000000, 2442.3700000000, 2429.2400000000, 2441.0600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 02:00:00+00', 2441.0600000000, 2444.3600000000, 2430.2000000000, 2434.3200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 03:00:00+00', 2434.3200000000, 2438.3400000000, 2434.2000000000, 2437.5500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 04:00:00+00', 2437.5500000000, 2440.1500000000, 2434.7900000000, 2435.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 05:00:00+00', 2435.0300000000, 2440.4100000000, 2432.2200000000, 2437.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 06:00:00+00', 2437.2700000000, 2437.2900000000, 2422.8500000000, 2427.4800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 07:00:00+00', 2427.4800000000, 2428.0300000000, 2414.4100000000, 2418.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 08:00:00+00', 2418.2700000000, 2421.1100000000, 2415.3300000000, 2416.8500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 09:00:00+00', 2416.8500000000, 2416.9000000000, 2401.3400000000, 2402.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 10:00:00+00', 2402.8100000000, 2403.0500000000, 2388.9900000000, 2395.8000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 11:00:00+00', 2395.8000000000, 2402.9200000000, 2389.0900000000, 2399.8700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 12:00:00+00', 2399.8700000000, 2408.8700000000, 2397.4600000000, 2405.6500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 13:00:00+00', 2405.6500000000, 2411.6200000000, 2405.1500000000, 2409.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 14:00:00+00', 2409.6000000000, 2415.4800000000, 2408.5800000000, 2412.7800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 15:00:00+00', 2412.7800000000, 2417.0400000000, 2409.2600000000, 2416.9200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 16:00:00+00', 2416.9200000000, 2419.1500000000, 2409.1600000000, 2411.1700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 17:00:00+00', 2411.1700000000, 2411.4400000000, 2407.5900000000, 2408.7000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 18:00:00+00', 2408.7000000000, 2410.6600000000, 2398.7100000000, 2404.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 19:00:00+00', 2404.2400000000, 2405.7500000000, 2404.0200000000, 2405.3200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 20:00:00+00', 2405.3200000000, 2409.4900000000, 2401.2200000000, 2401.3500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 21:00:00+00', 2401.3500000000, 2403.5900000000, 2388.1900000000, 2395.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 22:00:00+00', 2395.2400000000, 2405.3700000000, 2389.8500000000, 2396.9800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-17 23:00:00+00', 2396.9800000000, 2400.6800000000, 2383.0300000000, 2388.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 00:00:00+00', 2388.7600000000, 2397.4900000000, 2384.4400000000, 2387.0000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 01:00:00+00', 2387.0000000000, 2400.3200000000, 2386.8000000000, 2398.1200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 02:00:00+00', 2398.1200000000, 2404.2100000000, 2396.6800000000, 2400.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 03:00:00+00', 2400.5700000000, 2401.4900000000, 2392.5200000000, 2393.2100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 04:00:00+00', 2393.2100000000, 2393.5800000000, 2383.0000000000, 2384.1900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 05:00:00+00', 2384.1900000000, 2398.4000000000, 2381.5100000000, 2392.6500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 06:00:00+00', 2392.6500000000, 2398.5200000000, 2391.5200000000, 2395.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 07:00:00+00', 2395.2400000000, 2395.3300000000, 2393.8800000000, 2395.2800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 08:00:00+00', 2395.2800000000, 2395.4600000000, 2391.4100000000, 2392.9500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 09:00:00+00', 2392.9500000000, 2394.0000000000, 2384.2300000000, 2390.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 10:00:00+00', 2390.7100000000, 2397.3700000000, 2387.7300000000, 2393.9500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 11:00:00+00', 2393.9500000000, 2396.6000000000, 2389.5200000000, 2392.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 12:00:00+00', 2392.5300000000, 2401.4300000000, 2391.8000000000, 2397.9000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 13:00:00+00', 2397.9000000000, 2408.9700000000, 2396.7300000000, 2406.1200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 14:00:00+00', 2406.1200000000, 2418.6300000000, 2404.7200000000, 2417.9600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 15:00:00+00', 2417.9600000000, 2425.1900000000, 2414.7600000000, 2421.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 16:00:00+00', 2421.3300000000, 2424.1600000000, 2415.9900000000, 2417.6600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 17:00:00+00', 2417.6600000000, 2419.1300000000, 2416.1300000000, 2417.5100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 18:00:00+00', 2417.5100000000, 2418.8900000000, 2409.6600000000, 2413.5600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 19:00:00+00', 2413.5600000000, 2415.6500000000, 2407.2400000000, 2407.9800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 20:00:00+00', 2407.9800000000, 2418.7900000000, 2406.1600000000, 2418.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 21:00:00+00', 2418.5300000000, 2422.2600000000, 2411.7300000000, 2413.5600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 22:00:00+00', 2413.5600000000, 2420.9400000000, 2412.5200000000, 2416.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-18 23:00:00+00', 2416.7400000000, 2428.9100000000, 2416.0200000000, 2426.2800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 00:00:00+00', 2426.2800000000, 2432.0400000000, 2425.1900000000, 2431.5800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 01:00:00+00', 2431.5800000000, 2431.6600000000, 2426.6700000000, 2430.3800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 02:00:00+00', 2430.3800000000, 2434.8300000000, 2420.9100000000, 2422.2000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 03:00:00+00', 2422.2000000000, 2433.3400000000, 2420.1400000000, 2432.3900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 04:00:00+00', 2432.3900000000, 2433.9600000000, 2415.1400000000, 2416.9800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 05:00:00+00', 2416.9800000000, 2417.9100000000, 2413.6500000000, 2414.4700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 06:00:00+00', 2414.4700000000, 2421.5400000000, 2414.0200000000, 2421.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 07:00:00+00', 2421.2900000000, 2424.2400000000, 2408.9200000000, 2412.0600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 08:00:00+00', 2412.0600000000, 2414.4300000000, 2409.6700000000, 2409.7200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 09:00:00+00', 2409.7200000000, 2410.0900000000, 2407.0100000000, 2409.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 10:00:00+00', 2409.2900000000, 2409.8200000000, 2399.6200000000, 2406.1700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 11:00:00+00', 2406.1700000000, 2412.6200000000, 2404.4600000000, 2407.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 12:00:00+00', 2407.7400000000, 2418.4000000000, 2402.4100000000, 2415.9900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 13:00:00+00', 2415.9900000000, 2417.8500000000, 2414.1000000000, 2417.4400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 14:00:00+00', 2417.4400000000, 2422.7800000000, 2413.0300000000, 2422.4100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 15:00:00+00', 2422.4100000000, 2425.3500000000, 2412.9100000000, 2413.3800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 16:00:00+00', 2413.3800000000, 2416.0800000000, 2406.8300000000, 2408.7500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 17:00:00+00', 2408.7500000000, 2422.6200000000, 2404.1800000000, 2419.1000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 18:00:00+00', 2419.1000000000, 2420.3600000000, 2418.0400000000, 2419.2600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 19:00:00+00', 2419.2600000000, 2428.8300000000, 2417.8500000000, 2426.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 20:00:00+00', 2426.5700000000, 2432.6600000000, 2425.2700000000, 2430.8500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 21:00:00+00', 2430.8500000000, 2438.4300000000, 2430.0900000000, 2431.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 22:00:00+00', 2431.2700000000, 2433.8000000000, 2423.5700000000, 2426.5800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-19 23:00:00+00', 2426.5800000000, 2430.1600000000, 2425.4400000000, 2425.5000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 00:00:00+00', 2425.5000000000, 2436.6700000000, 2423.8700000000, 2431.9700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 01:00:00+00', 2431.9700000000, 2434.8100000000, 2429.5200000000, 2430.7300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 02:00:00+00', 2430.7300000000, 2431.6800000000, 2423.0900000000, 2428.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 03:00:00+00', 2428.0300000000, 2440.8700000000, 2427.4700000000, 2438.2300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 04:00:00+00', 2438.2300000000, 2440.4000000000, 2433.9000000000, 2437.5000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 05:00:00+00', 2437.5000000000, 2437.8900000000, 2431.2300000000, 2431.3300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 06:00:00+00', 2431.3300000000, 2437.1300000000, 2428.5000000000, 2436.2800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 07:00:00+00', 2436.2800000000, 2442.8000000000, 2435.2300000000, 2442.5900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 08:00:00+00', 2442.5900000000, 2442.7600000000, 2440.3400000000, 2441.0200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 09:00:00+00', 2441.0200000000, 2448.5600000000, 2440.9200000000, 2447.4700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 10:00:00+00', 2447.4700000000, 2449.3400000000, 2441.5300000000, 2444.6400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 11:00:00+00', 2444.6400000000, 2444.9700000000, 2439.8300000000, 2440.4000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 12:00:00+00', 2440.4000000000, 2447.3600000000, 2438.8800000000, 2446.5900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 13:00:00+00', 2446.5900000000, 2456.3100000000, 2444.8800000000, 2453.2800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 14:00:00+00', 2453.2800000000, 2461.3800000000, 2447.8700000000, 2458.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 15:00:00+00', 2458.6000000000, 2467.7900000000, 2456.4600000000, 2462.1000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 16:00:00+00', 2462.1000000000, 2462.2700000000, 2452.6700000000, 2452.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 17:00:00+00', 2452.7100000000, 2454.2400000000, 2450.7000000000, 2454.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 18:00:00+00', 2454.0100000000, 2457.3500000000, 2451.7300000000, 2455.8500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 19:00:00+00', 2455.8500000000, 2458.5000000000, 2450.5200000000, 2452.9300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 20:00:00+00', 2452.9300000000, 2458.0900000000, 2451.1400000000, 2457.9100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 21:00:00+00', 2457.9100000000, 2461.3600000000, 2454.9000000000, 2461.2500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 22:00:00+00', 2461.2500000000, 2466.0300000000, 2458.1900000000, 2463.4000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-20 23:00:00+00', 2463.4000000000, 2466.6100000000, 2461.4900000000, 2465.5600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 00:00:00+00', 2465.5600000000, 2469.5100000000, 2457.8500000000, 2467.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 01:00:00+00', 2467.7100000000, 2467.9900000000, 2459.9500000000, 2463.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 02:00:00+00', 2463.0300000000, 2470.5400000000, 2461.7700000000, 2466.9600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 03:00:00+00', 2466.9600000000, 2482.8500000000, 2464.2800000000, 2481.1400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 04:00:00+00', 2481.1400000000, 2484.3000000000, 2472.3000000000, 2474.6700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 05:00:00+00', 2474.6700000000, 2481.3000000000, 2473.4600000000, 2479.8400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 06:00:00+00', 2479.8400000000, 2484.4400000000, 2479.6800000000, 2483.7500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 07:00:00+00', 2483.7500000000, 2486.2100000000, 2466.3500000000, 2472.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 08:00:00+00', 2472.7600000000, 2479.0800000000, 2468.5000000000, 2472.2200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 09:00:00+00', 2472.2200000000, 2478.5600000000, 2467.5300000000, 2478.0300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 10:00:00+00', 2478.0300000000, 2484.8100000000, 2476.5700000000, 2481.8900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 11:00:00+00', 2481.8900000000, 2482.1400000000, 2478.1100000000, 2478.3500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 12:00:00+00', 2478.3500000000, 2481.2000000000, 2475.6900000000, 2478.4200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 13:00:00+00', 2478.4200000000, 2483.3100000000, 2473.8900000000, 2475.3800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 14:00:00+00', 2475.3800000000, 2479.1300000000, 2474.3600000000, 2475.7000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 15:00:00+00', 2475.7000000000, 2477.2300000000, 2464.7800000000, 2467.2500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 16:00:00+00', 2467.2500000000, 2467.8700000000, 2455.1500000000, 2455.4100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 17:00:00+00', 2455.4100000000, 2459.0400000000, 2454.6900000000, 2455.6100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 18:00:00+00', 2455.6100000000, 2459.4700000000, 2454.4300000000, 2457.4800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 19:00:00+00', 2457.4800000000, 2469.9600000000, 2455.9100000000, 2462.4600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 20:00:00+00', 2462.4600000000, 2466.1900000000, 2460.7600000000, 2463.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 21:00:00+00', 2463.7100000000, 2466.3100000000, 2456.0200000000, 2459.0700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 22:00:00+00', 2459.0700000000, 2463.6900000000, 2450.9000000000, 2452.7800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-21 23:00:00+00', 2452.7800000000, 2462.0600000000, 2451.1800000000, 2456.6600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 00:00:00+00', 2456.6600000000, 2456.9500000000, 2452.8100000000, 2454.1200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 01:00:00+00', 2454.1200000000, 2459.2700000000, 2449.3900000000, 2458.5400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 02:00:00+00', 2458.5400000000, 2469.1400000000, 2455.2300000000, 2464.4500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 03:00:00+00', 2464.4500000000, 2469.7400000000, 2463.0700000000, 2467.8900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 04:00:00+00', 2467.8900000000, 2468.6200000000, 2465.9200000000, 2466.1600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 05:00:00+00', 2466.1600000000, 2471.0300000000, 2458.0800000000, 2461.0900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 06:00:00+00', 2461.0900000000, 2470.1800000000, 2457.7600000000, 2468.5500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 07:00:00+00', 2468.5500000000, 2470.4900000000, 2466.1300000000, 2467.4300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 08:00:00+00', 2467.4300000000, 2468.9200000000, 2462.7300000000, 2464.1100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 09:00:00+00', 2464.1100000000, 2472.8100000000, 2463.6000000000, 2469.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 10:00:00+00', 2469.7600000000, 2477.1100000000, 2467.8900000000, 2476.9100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 11:00:00+00', 2476.9100000000, 2480.0300000000, 2466.7900000000, 2469.6800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 12:00:00+00', 2469.6800000000, 2471.8700000000, 2468.0000000000, 2471.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 13:00:00+00', 2471.2900000000, 2476.0100000000, 2468.3600000000, 2473.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 14:00:00+00', 2473.2700000000, 2483.5300000000, 2471.8000000000, 2483.3200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 15:00:00+00', 2483.3200000000, 2489.5900000000, 2471.7100000000, 2475.7100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 16:00:00+00', 2475.7100000000, 2478.4100000000, 2475.3100000000, 2476.6700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 17:00:00+00', 2476.6700000000, 2479.2000000000, 2469.1600000000, 2474.4900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 18:00:00+00', 2474.4900000000, 2478.2800000000, 2473.9300000000, 2474.8600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 19:00:00+00', 2474.8600000000, 2475.8400000000, 2469.6300000000, 2472.7600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 20:00:00+00', 2472.7600000000, 2472.9900000000, 2470.9500000000, 2471.1900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 21:00:00+00', 2471.1900000000, 2472.3500000000, 2471.1300000000, 2472.2100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 22:00:00+00', 2472.2100000000, 2475.4800000000, 2464.4900000000, 2467.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-22 23:00:00+00', 2467.2700000000, 2479.9100000000, 2466.3400000000, 2478.1500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 00:00:00+00', 2478.1500000000, 2478.5000000000, 2466.3100000000, 2469.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 01:00:00+00', 2469.5300000000, 2483.9300000000, 2465.9000000000, 2483.0600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 02:00:00+00', 2483.0600000000, 2483.9600000000, 2466.0400000000, 2468.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 03:00:00+00', 2468.2700000000, 2479.5000000000, 2466.2100000000, 2476.1300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 04:00:00+00', 2476.1300000000, 2477.9300000000, 2475.2300000000, 2476.1800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 05:00:00+00', 2476.1800000000, 2482.2700000000, 2476.1800000000, 2482.2300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 06:00:00+00', 2482.2300000000, 2485.0800000000, 2477.6300000000, 2479.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 07:00:00+00', 2479.2400000000, 2484.2000000000, 2470.4400000000, 2472.3800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 08:00:00+00', 2472.3800000000, 2474.4300000000, 2467.4600000000, 2469.1000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 09:00:00+00', 2469.1000000000, 2469.4900000000, 2443.8700000000, 2446.6200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 10:00:00+00', 2446.6200000000, 2446.9900000000, 2436.2000000000, 2438.9300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 11:00:00+00', 2438.9300000000, 2440.6300000000, 2428.0000000000, 2428.1000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 12:00:00+00', 2428.1000000000, 2432.3300000000, 2427.2200000000, 2432.2600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 13:00:00+00', 2432.2600000000, 2437.0000000000, 2422.5000000000, 2424.0900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 14:00:00+00', 2424.0900000000, 2430.3100000000, 2415.3100000000, 2417.4200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 15:00:00+00', 2417.4200000000, 2418.2400000000, 2412.1700000000, 2414.6900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 16:00:00+00', 2414.6900000000, 2418.8400000000, 2410.5100000000, 2415.6200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 17:00:00+00', 2415.6200000000, 2418.7500000000, 2412.5300000000, 2416.4900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 18:00:00+00', 2416.4900000000, 2418.6500000000, 2408.1900000000, 2409.8400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 19:00:00+00', 2409.8400000000, 2418.8700000000, 2409.4900000000, 2413.8800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 20:00:00+00', 2413.8800000000, 2419.8300000000, 2408.6100000000, 2413.2200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 21:00:00+00', 2413.2200000000, 2415.5900000000, 2409.8800000000, 2411.5100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 22:00:00+00', 2411.5100000000, 2418.1600000000, 2407.4600000000, 2410.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-23 23:00:00+00', 2410.0500000000, 2411.3000000000, 2396.0700000000, 2401.5800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 00:00:00+00', 2401.5800000000, 2402.9800000000, 2390.0700000000, 2390.5500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 01:00:00+00', 2390.5500000000, 2394.3600000000, 2384.0700000000, 2384.5300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 02:00:00+00', 2384.5300000000, 2388.9000000000, 2383.7100000000, 2386.2900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 03:00:00+00', 2386.2900000000, 2391.0000000000, 2385.7600000000, 2389.8400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 04:00:00+00', 2389.8400000000, 2393.8700000000, 2389.4800000000, 2393.7500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 05:00:00+00', 2393.7500000000, 2396.8900000000, 2392.8900000000, 2395.7200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 06:00:00+00', 2395.7200000000, 2398.5400000000, 2391.5100000000, 2392.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 07:00:00+00', 2392.2400000000, 2395.5600000000, 2389.4100000000, 2395.4200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 08:00:00+00', 2395.4200000000, 2398.6100000000, 2391.6000000000, 2397.3200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 09:00:00+00', 2397.3200000000, 2398.0800000000, 2386.2700000000, 2386.9700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 10:00:00+00', 2386.9700000000, 2389.5600000000, 2381.7800000000, 2383.0100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 11:00:00+00', 2383.0100000000, 2385.8800000000, 2377.2900000000, 2384.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 12:00:00+00', 2384.8100000000, 2385.5800000000, 2381.5400000000, 2385.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 13:00:00+00', 2385.2400000000, 2386.8500000000, 2382.3900000000, 2385.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 14:00:00+00', 2385.6000000000, 2397.1800000000, 2382.1000000000, 2394.2600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 15:00:00+00', 2394.2600000000, 2400.1700000000, 2393.0900000000, 2397.4400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 16:00:00+00', 2397.4400000000, 2399.4100000000, 2392.8700000000, 2394.2100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 17:00:00+00', 2394.2100000000, 2396.3500000000, 2393.8400000000, 2394.0800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 18:00:00+00', 2394.0800000000, 2394.9900000000, 2389.2600000000, 2389.7700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 19:00:00+00', 2389.7700000000, 2394.2800000000, 2372.7000000000, 2376.5000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 20:00:00+00', 2376.5000000000, 2382.2000000000, 2374.9400000000, 2378.1900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 21:00:00+00', 2378.1900000000, 2379.0500000000, 2376.6000000000, 2378.0500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 22:00:00+00', 2378.0500000000, 2383.5600000000, 2354.1700000000, 2356.5700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-24 23:00:00+00', 2356.5700000000, 2362.9200000000, 2352.9800000000, 2360.2700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 00:00:00+00', 2360.2700000000, 2366.8400000000, 2357.4400000000, 2366.3600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 01:00:00+00', 2366.3600000000, 2373.9100000000, 2366.1200000000, 2371.4800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 02:00:00+00', 2371.4800000000, 2373.2800000000, 2357.2200000000, 2362.2400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 03:00:00+00', 2362.2400000000, 2364.6800000000, 2353.1700000000, 2356.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 04:00:00+00', 2356.8100000000, 2361.0400000000, 2356.5200000000, 2358.6700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 05:00:00+00', 2358.6700000000, 2359.0300000000, 2356.3800000000, 2357.6800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 06:00:00+00', 2357.6800000000, 2358.6300000000, 2352.9300000000, 2357.3600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 07:00:00+00', 2357.3600000000, 2363.8200000000, 2354.3600000000, 2354.8100000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 08:00:00+00', 2354.8100000000, 2357.7400000000, 2352.2900000000, 2356.6000000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 09:00:00+00', 2356.6000000000, 2367.9300000000, 2350.7700000000, 2361.8600000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 10:00:00+00', 2361.8600000000, 2366.7300000000, 2358.6400000000, 2358.7300000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 11:00:00+00', 2358.7300000000, 2366.5300000000, 2352.8000000000, 2364.2200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 12:00:00+00', 2364.2200000000, 2364.7200000000, 2355.9500000000, 2360.5500000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 13:00:00+00', 2360.5500000000, 2365.9300000000, 2359.3500000000, 2363.5200000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 14:00:00+00', 2363.5200000000, 2367.4700000000, 2361.5300000000, 2362.6800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 15:00:00+00', 2362.6800000000, 2368.1100000000, 2348.8200000000, 2350.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 16:00:00+00', 2350.9400000000, 2352.3900000000, 2339.2900000000, 2341.7700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 17:00:00+00', 2341.7700000000, 2346.2600000000, 2340.8600000000, 2344.7400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 18:00:00+00', 2344.7400000000, 2346.1700000000, 2342.8900000000, 2342.9400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 19:00:00+00', 2342.9400000000, 2347.1700000000, 2342.5500000000, 2343.0700000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 20:00:00+00', 2343.0700000000, 2354.5000000000, 2343.0200000000, 2351.5400000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 21:00:00+00', 2351.5400000000, 2360.0800000000, 2347.4800000000, 2358.5900000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 22:00:00+00', 2358.5900000000, 2366.8400000000, 2355.2300000000, 2363.9800000000);
INSERT INTO public.market_candles VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '2026-01-25 23:00:00+00', 2363.9800000000, 2364.2400000000, 2361.2000000000, 2363.7500000000);


--
-- Data for Name: market_datasets; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.market_datasets VALUES ('84508a81-8fbb-46d7-94a1-fc51fc0ef205', '8916341d-2f00-41b3-b550-5dbc81453bd3', 'XAUUSD', 'H1', 'DEMO', 'synthetic generator demo_data.candles v1 (seed = symbol:timeframe)', NULL, NULL, '08a2c2c55271d0680cf35f4d3b7bfd5d6acc53d33cc234820b9889c154c1ef9e', 600, '2026-01-01 00:00:00+00', '2026-01-25 23:00:00+00', 'UTC', '{"bar_count": 600, "declared_step_minutes": 60, "modal_step_minutes": 60, "timeframe_matches": true, "gaps_total": 0, "gaps_weekend": 0, "gaps_other": 0, "largest_gap_minutes": 0, "gap_examples": [], "flat_bars": 0, "warnings": []}', '2026-12-22 10:13:07.193057+00', 'NOT_APPLICABLE');


--
-- Data for Name: market_ticks; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: notifications; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.notifications VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.072618+00', 'POSITION', 'info', 'Paper BUY 0.1 XAUUSD @ 2650.3', 'price source: MANUAL', 'null', NULL, false, '4ff7fb02-f5ff-4082-8b49-80063f6ed047');
INSERT INTO public.notifications VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.092595+00', 'POSITION', 'info', 'Paper BUY 0.1 XAUUSD @ 2650.3', 'price source: MANUAL', 'null', NULL, false, 'f049409e-8dd1-485b-bdf4-0bf56538c801');
INSERT INTO public.notifications VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:07.134199+00', 'POSITION', 'info', 'Paper position closed (MANUAL) XAUUSD', 'P&L 47.0000000000', 'null', NULL, false, 'f39e46e6-e6a3-4e43-8ff3-3e1bbb463a5d');


--
-- Data for Name: orders; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.orders VALUES ('6b56d4c1-30f5-473e-8be9-c7d43364cf3c', '062a4115-602f-502a-aaea-63656ee42e48', 'BUY', 'MARKET', 0.1000000000, NULL, 2650.3000000000, 2645.0000000000, 2670.0000000000, 'FILLED', NULL, 'v100-order-1', 'c8b0c29e-b716-4d8f-8ee0-601bfd3112f4', '2026-12-22 10:13:07.066601+00', '2026-12-22 10:13:07.074021+00', 'PAPER', 'XAUUSD', '1534844a3e23363d95f016279c137734d39f394be410df62c0adc6f6280eb1aa', NULL, NULL, '25af6b0c-12c7-4176-b0e2-4f9839384610', '2026-12-22 10:13:07.07161+00');
INSERT INTO public.orders VALUES ('6b56d4c1-30f5-473e-8be9-c7d43364cf3c', '062a4115-602f-502a-aaea-63656ee42e48', 'BUY', 'MARKET', 0.1000000000, NULL, 2650.3000000000, 2645.0000000000, 2670.0000000000, 'FILLED', NULL, 'v100-order-2', 'a271efa6-d2ca-4524-a383-081244610e43', '2026-12-22 10:13:07.09012+00', '2026-12-22 10:13:07.09297+00', 'PAPER', 'XAUUSD', '1534844a3e23363d95f016279c137734d39f394be410df62c0adc6f6280eb1aa', NULL, NULL, 'a23cd500-2103-467d-9d3a-287fe767875b', '2026-12-22 10:13:07.092377+00');


--
-- Data for Name: positions; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.positions VALUES ('6b56d4c1-30f5-473e-8be9-c7d43364cf3c', 'PAPER', 'XAUUSD', 'BUY', 0.1000000000, 2650.3000000000, 2645.0000000000, 2670.0000000000, '2026-12-22 10:13:07.070535+00', NULL, NULL, NULL, 0.0000000000, 'OPEN', NULL, NULL, 'paper fill on MANUAL quote', '25af6b0c-12c7-4176-b0e2-4f9839384610');
INSERT INTO public.positions VALUES ('6b56d4c1-30f5-473e-8be9-c7d43364cf3c', 'PAPER', 'XAUUSD', 'BUY', 0.1000000000, 2650.3000000000, 2645.0000000000, 2670.0000000000, '2026-12-22 10:13:07.092008+00', '2026-12-22 10:13:07.132872+00', 2655.0000000000, 47.0000000000, 0.0000000000, 'CLOSED', 'MANUAL', NULL, 'paper fill on MANUAL quote', 'a23cd500-2103-467d-9d3a-287fe767875b');


--
-- Data for Name: risk_configurations; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.risk_configurations VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', NULL, 1.0000000000, 3.0000000000, 6.0000000000, NULL, 15.0000000000, NULL, 3, NULL, true, '2026-12-22 10:13:07.037569+00', '0d41bb00-4f1a-40d3-8599-f2958e6ddf20', '2026-12-22 10:13:07.026695+00', '2026-12-22 10:13:07.039037+00', NULL);


--
-- Data for Name: strategies; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.strategies VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', 'RSI Mean Reversion', 'DRAFT', false, '4036a0ca-602c-4b88-a1fc-efad88f7f63f', '2026-12-22 10:13:07.148255+00', '2026-12-22 10:13:07.14826+00');
INSERT INTO public.strategies VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', 'Donchian Breakout', 'DRAFT', false, '9a8b8fe5-a9b3-4713-8604-8e071989a855', '2026-12-22 10:13:07.151022+00', '2026-12-22 10:13:07.151028+00');
INSERT INTO public.strategies VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', 'EMA Trend Cross', 'DRAFT', false, 'afcb955a-aa27-47d1-a447-f58f1fd155f1', '2026-12-22 10:13:07.146686+00', '2026-12-22 10:13:07.17279+00');


--
-- Data for Name: strategy_versions; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.strategy_versions VALUES ('afcb955a-aa27-47d1-a447-f58f1fd155f1', 1, 'TEMPLATE', NULL, '{"schema_version": 1, "indicators": {"fast": {"type": "ema", "period": 20, "source": "close"}, "slow": {"type": "ema", "period": 50, "source": "close"}}, "entry_long": {"all": [{"op": "cross_above", "left": "fast", "right": "slow"}], "any": []}, "entry_short": {"all": [{"op": "cross_below", "left": "fast", "right": "slow"}], "any": []}, "exit_long": null, "exit_short": null, "stop_loss": {"type": "atr", "value": 2.0, "period": 14}, "take_profit": {"type": "r_multiple", "value": 2.0}, "trailing_stop": null, "exit_after_bars": null}', 'VALID', 'ANALYSIS_ONLY', '2026-12-22 10:13:07.149456+00', 'a4289a57-02fd-4735-8d76-4f4f46f9c221');
INSERT INTO public.strategy_versions VALUES ('4036a0ca-602c-4b88-a1fc-efad88f7f63f', 1, 'TEMPLATE', NULL, '{"schema_version": 1, "indicators": {"rsi": {"type": "rsi", "period": 14, "source": "close"}, "trend": {"type": "sma", "period": 200, "source": "close"}}, "entry_long": {"all": [{"op": "cross_above", "left": "rsi", "right": 30.0}, {"op": "gt", "left": "close", "right": "trend"}], "any": []}, "entry_short": null, "exit_long": {"all": [], "any": [{"op": "gt", "left": "rsi", "right": 65.0}]}, "exit_short": null, "stop_loss": {"type": "atr", "value": 1.5, "period": 14}, "take_profit": {"type": "r_multiple", "value": 1.5}, "trailing_stop": null, "exit_after_bars": null}', 'VALID', 'ANALYSIS_ONLY', '2026-12-22 10:13:07.151425+00', '1f6a1d19-d0c4-4204-93ab-344f7eec760a');
INSERT INTO public.strategy_versions VALUES ('9a8b8fe5-a9b3-4713-8604-8e071989a855', 1, 'TEMPLATE', NULL, '{"schema_version": 1, "indicators": {"hi": {"type": "highest", "period": 20, "source": "high"}, "lo": {"type": "lowest", "period": 20, "source": "low"}}, "entry_long": {"all": [{"op": "gt", "left": "close", "right": "hi"}], "any": []}, "entry_short": {"all": [{"op": "lt", "left": "close", "right": "lo"}], "any": []}, "exit_long": null, "exit_short": null, "stop_loss": {"type": "atr", "value": 2.0, "period": 20}, "take_profit": {"type": "r_multiple", "value": 2.5}, "trailing_stop": null, "exit_after_bars": null}', 'VALID', 'ANALYSIS_ONLY', '2026-12-22 10:13:07.152068+00', 'de19fae0-eb7e-4b72-bd0d-6e9a25118463');
INSERT INTO public.strategy_versions VALUES ('afcb955a-aa27-47d1-a447-f58f1fd155f1', 2, 'VISUAL', NULL, '{"schema_version": 1, "indicators": {"fast": {"type": "ema", "period": 20, "source": "close"}, "slow": {"type": "ema", "period": 50, "source": "close"}}, "entry_long": {"all": [{"op": "cross_above", "left": "fast", "right": "slow"}], "any": []}, "entry_short": {"all": [{"op": "cross_below", "left": "fast", "right": "slow"}], "any": []}, "exit_long": null, "exit_short": null, "stop_loss": {"type": "atr", "value": 2.0, "period": 14}, "take_profit": {"type": "r_multiple", "value": 2.0}, "trailing_stop": null, "exit_after_bars": null}', 'VALID', 'ANALYSIS_ONLY', '2026-12-22 10:13:07.174633+00', '59575b83-9efb-4927-b6a3-1c75743821c3');


--
-- Data for Name: trading_accounts; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.trading_accounts VALUES ('8916341d-2f00-41b3-b550-5dbc81453bd3', 'Paper v1', 'PAPER', NULL, NULL, 'USD', NULL, '6b56d4c1-30f5-473e-8be9-c7d43364cf3c', '2026-12-22 10:13:07.001345+00', '2026-12-22 10:13:07.001351+00', false);


--
-- Data for Name: trading_signals; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: user_sessions; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.users VALUES ('owner@local.gts', 'Owner', 'fa', true, '8916341d-2f00-41b3-b550-5dbc81453bd3', '2026-12-22 10:13:06.937579+00', '2026-12-22 10:13:06.937588+00', NULL, 'owner');


--
-- Data for Name: walkforward_runs; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: ai_requests pk_ai_requests; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_requests
    ADD CONSTRAINT pk_ai_requests PRIMARY KEY (id);


--
-- Name: app_settings pk_app_settings; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.app_settings
    ADD CONSTRAINT pk_app_settings PRIMARY KEY (user_id, key);


--
-- Name: audit_logs pk_audit_logs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT pk_audit_logs PRIMARY KEY (id);


--
-- Name: backtest_runs pk_backtest_runs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backtest_runs
    ADD CONSTRAINT pk_backtest_runs PRIMARY KEY (id);


--
-- Name: contract_specs pk_contract_specs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.contract_specs
    ADD CONSTRAINT pk_contract_specs PRIMARY KEY (id);


--
-- Name: fx_rates pk_fx_rates; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fx_rates
    ADD CONSTRAINT pk_fx_rates PRIMARY KEY (id);


--
-- Name: instruments pk_instruments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.instruments
    ADD CONSTRAINT pk_instruments PRIMARY KEY (id);


--
-- Name: ledger_entries pk_ledger_entries; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ledger_entries
    ADD CONSTRAINT pk_ledger_entries PRIMARY KEY (id);


--
-- Name: market_candles pk_market_candles; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_candles
    ADD CONSTRAINT pk_market_candles PRIMARY KEY (dataset_id, t);


--
-- Name: market_datasets pk_market_datasets; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_datasets
    ADD CONSTRAINT pk_market_datasets PRIMARY KEY (id);


--
-- Name: market_ticks pk_market_ticks; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_ticks
    ADD CONSTRAINT pk_market_ticks PRIMARY KEY (id);


--
-- Name: notifications pk_notifications; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT pk_notifications PRIMARY KEY (id);


--
-- Name: orders pk_orders; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT pk_orders PRIMARY KEY (id);


--
-- Name: positions pk_positions; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.positions
    ADD CONSTRAINT pk_positions PRIMARY KEY (id);


--
-- Name: risk_configurations pk_risk_configurations; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.risk_configurations
    ADD CONSTRAINT pk_risk_configurations PRIMARY KEY (id);


--
-- Name: strategies pk_strategies; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.strategies
    ADD CONSTRAINT pk_strategies PRIMARY KEY (id);


--
-- Name: strategy_versions pk_strategy_versions; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.strategy_versions
    ADD CONSTRAINT pk_strategy_versions PRIMARY KEY (id);


--
-- Name: trading_accounts pk_trading_accounts; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.trading_accounts
    ADD CONSTRAINT pk_trading_accounts PRIMARY KEY (id);


--
-- Name: trading_signals pk_trading_signals; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.trading_signals
    ADD CONSTRAINT pk_trading_signals PRIMARY KEY (id);


--
-- Name: user_sessions pk_user_sessions; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_sessions
    ADD CONSTRAINT pk_user_sessions PRIMARY KEY (id);


--
-- Name: users pk_users; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT pk_users PRIMARY KEY (id);


--
-- Name: walkforward_runs pk_walkforward_runs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.walkforward_runs
    ADD CONSTRAINT pk_walkforward_runs PRIMARY KEY (id);


--
-- Name: contract_specs uq_contract_specs_user_symbol_profile; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.contract_specs
    ADD CONSTRAINT uq_contract_specs_user_symbol_profile UNIQUE (user_id, symbol, profile);


--
-- Name: fx_rates uq_fx_rates_user_pair; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fx_rates
    ADD CONSTRAINT uq_fx_rates_user_pair UNIQUE (user_id, base, quote);


--
-- Name: instruments uq_instruments_symbol; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.instruments
    ADD CONSTRAINT uq_instruments_symbol UNIQUE (symbol);


--
-- Name: market_datasets uq_market_datasets_user_content; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_datasets
    ADD CONSTRAINT uq_market_datasets_user_content UNIQUE (user_id, symbol, timeframe, data_sha256);


--
-- Name: orders uq_orders_idempotency_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT uq_orders_idempotency_key UNIQUE (idempotency_key);


--
-- Name: strategy_versions uq_strategy_versions_strategy_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.strategy_versions
    ADD CONSTRAINT uq_strategy_versions_strategy_id UNIQUE (strategy_id, version);


--
-- Name: user_sessions uq_user_sessions_token_sha256; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_sessions
    ADD CONSTRAINT uq_user_sessions_token_sha256 UNIQUE (token_sha256);


--
-- Name: users uq_users_email; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT uq_users_email UNIQUE (email);


--
-- Name: ix_ai_requests_user_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ai_requests_user_created ON public.ai_requests USING btree (user_id, created_at);


--
-- Name: ix_backtest_runs_user_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_backtest_runs_user_created ON public.backtest_runs USING btree (user_id, created_at);


--
-- Name: ix_ledger_account_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ledger_account_time ON public.ledger_entries USING btree (account_id, occurred_at);


--
-- Name: ix_notifications_user_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notifications_user_created ON public.notifications USING btree (user_id, created_at);


--
-- Name: ix_positions_account_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_positions_account_status ON public.positions USING btree (account_id, status);


--
-- Name: ix_ticks_instr_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ticks_instr_time ON public.market_ticks USING btree (instrument_id, event_timestamp);


--
-- Name: ai_requests fk_ai_requests_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_requests
    ADD CONSTRAINT fk_ai_requests_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: app_settings fk_app_settings_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.app_settings
    ADD CONSTRAINT fk_app_settings_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: audit_logs fk_audit_logs_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT fk_audit_logs_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: backtest_runs fk_backtest_runs_dataset_id_market_datasets; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backtest_runs
    ADD CONSTRAINT fk_backtest_runs_dataset_id_market_datasets FOREIGN KEY (dataset_id) REFERENCES public.market_datasets(id);


--
-- Name: backtest_runs fk_backtest_runs_strategy_version_id_strategy_versions; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backtest_runs
    ADD CONSTRAINT fk_backtest_runs_strategy_version_id_strategy_versions FOREIGN KEY (strategy_version_id) REFERENCES public.strategy_versions(id);


--
-- Name: backtest_runs fk_backtest_runs_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backtest_runs
    ADD CONSTRAINT fk_backtest_runs_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: contract_specs fk_contract_specs_account_id_trading_accounts; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.contract_specs
    ADD CONSTRAINT fk_contract_specs_account_id_trading_accounts FOREIGN KEY (account_id) REFERENCES public.trading_accounts(id);


--
-- Name: contract_specs fk_contract_specs_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.contract_specs
    ADD CONSTRAINT fk_contract_specs_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: fx_rates fk_fx_rates_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fx_rates
    ADD CONSTRAINT fk_fx_rates_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: ledger_entries fk_ledger_entries_account_id_trading_accounts; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ledger_entries
    ADD CONSTRAINT fk_ledger_entries_account_id_trading_accounts FOREIGN KEY (account_id) REFERENCES public.trading_accounts(id);


--
-- Name: ledger_entries fk_ledger_entries_position_id_positions; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ledger_entries
    ADD CONSTRAINT fk_ledger_entries_position_id_positions FOREIGN KEY (position_id) REFERENCES public.positions(id);


--
-- Name: market_candles fk_market_candles_dataset_id_market_datasets; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_candles
    ADD CONSTRAINT fk_market_candles_dataset_id_market_datasets FOREIGN KEY (dataset_id) REFERENCES public.market_datasets(id) ON DELETE CASCADE;


--
-- Name: market_datasets fk_market_datasets_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_datasets
    ADD CONSTRAINT fk_market_datasets_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: market_ticks fk_market_ticks_instrument_id_instruments; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_ticks
    ADD CONSTRAINT fk_market_ticks_instrument_id_instruments FOREIGN KEY (instrument_id) REFERENCES public.instruments(id);


--
-- Name: notifications fk_notifications_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT fk_notifications_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: orders fk_orders_account_id_trading_accounts; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT fk_orders_account_id_trading_accounts FOREIGN KEY (account_id) REFERENCES public.trading_accounts(id);


--
-- Name: orders fk_orders_instrument_id_instruments; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT fk_orders_instrument_id_instruments FOREIGN KEY (instrument_id) REFERENCES public.instruments(id);


--
-- Name: orders fk_orders_position_id_positions; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT fk_orders_position_id_positions FOREIGN KEY (position_id) REFERENCES public.positions(id);


--
-- Name: orders fk_orders_strategy_id_strategies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT fk_orders_strategy_id_strategies FOREIGN KEY (strategy_id) REFERENCES public.strategies(id);


--
-- Name: positions fk_positions_account_id_trading_accounts; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.positions
    ADD CONSTRAINT fk_positions_account_id_trading_accounts FOREIGN KEY (account_id) REFERENCES public.trading_accounts(id);


--
-- Name: positions fk_positions_strategy_id_strategies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.positions
    ADD CONSTRAINT fk_positions_strategy_id_strategies FOREIGN KEY (strategy_id) REFERENCES public.strategies(id);


--
-- Name: risk_configurations fk_risk_configurations_account_id_trading_accounts; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.risk_configurations
    ADD CONSTRAINT fk_risk_configurations_account_id_trading_accounts FOREIGN KEY (account_id) REFERENCES public.trading_accounts(id);


--
-- Name: risk_configurations fk_risk_configurations_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.risk_configurations
    ADD CONSTRAINT fk_risk_configurations_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: strategies fk_strategies_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.strategies
    ADD CONSTRAINT fk_strategies_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: strategy_versions fk_strategy_versions_strategy_id_strategies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.strategy_versions
    ADD CONSTRAINT fk_strategy_versions_strategy_id_strategies FOREIGN KEY (strategy_id) REFERENCES public.strategies(id);


--
-- Name: trading_accounts fk_trading_accounts_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.trading_accounts
    ADD CONSTRAINT fk_trading_accounts_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: trading_signals fk_trading_signals_instrument_id_instruments; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.trading_signals
    ADD CONSTRAINT fk_trading_signals_instrument_id_instruments FOREIGN KEY (instrument_id) REFERENCES public.instruments(id);


--
-- Name: trading_signals fk_trading_signals_strategy_id_strategies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.trading_signals
    ADD CONSTRAINT fk_trading_signals_strategy_id_strategies FOREIGN KEY (strategy_id) REFERENCES public.strategies(id);


--
-- Name: trading_signals fk_trading_signals_strategy_version_id_strategy_versions; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.trading_signals
    ADD CONSTRAINT fk_trading_signals_strategy_version_id_strategy_versions FOREIGN KEY (strategy_version_id) REFERENCES public.strategy_versions(id);


--
-- Name: user_sessions fk_user_sessions_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_sessions
    ADD CONSTRAINT fk_user_sessions_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: walkforward_runs fk_walkforward_runs_dataset_id_market_datasets; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.walkforward_runs
    ADD CONSTRAINT fk_walkforward_runs_dataset_id_market_datasets FOREIGN KEY (dataset_id) REFERENCES public.market_datasets(id);


--
-- Name: walkforward_runs fk_walkforward_runs_strategy_version_id_strategy_versions; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.walkforward_runs
    ADD CONSTRAINT fk_walkforward_runs_strategy_version_id_strategy_versions FOREIGN KEY (strategy_version_id) REFERENCES public.strategy_versions(id);


--
-- Name: walkforward_runs fk_walkforward_runs_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.walkforward_runs
    ADD CONSTRAINT fk_walkforward_runs_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- PostgreSQL database dump complete
--


