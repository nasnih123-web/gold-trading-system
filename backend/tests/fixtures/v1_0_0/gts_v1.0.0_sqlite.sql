BEGIN TRANSACTION;
CREATE TABLE ai_requests (
	user_id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	provider VARCHAR(30) NOT NULL, 
	model VARCHAR(120) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	prompt_tokens INTEGER, 
	completion_tokens INTEGER, 
	latency_ms INTEGER, 
	cost_usd NUMERIC(28, 10), 
	error TEXT, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_ai_requests PRIMARY KEY (id), 
	CONSTRAINT fk_ai_requests_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE TABLE alembic_version (
	version_num VARCHAR(32) NOT NULL, 
	CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);
INSERT INTO "alembic_version" VALUES('0005_v1_trading_core');
CREATE TABLE app_settings (
	user_id CHAR(32) NOT NULL, 
	"key" VARCHAR(80) NOT NULL, 
	value JSON NOT NULL, 
	updated_at DATETIME NOT NULL, 
	CONSTRAINT pk_app_settings PRIMARY KEY (user_id, "key"), 
	CONSTRAINT fk_app_settings_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
);
INSERT INTO "app_settings" VALUES('e57d66339d354696a1896be7c73e250b','manual_quotes','{"v": {"XAUUSD": {"bid": "2655.0", "ask": "2655.3", "source": "FIXTURE quote", "as_of": "2026-12-22T10:13:03.432073+00:00"}}}','2026-12-22 10:13:03.433363');
CREATE TABLE audit_logs (
	user_id CHAR(32), 
	occurred_at DATETIME NOT NULL, 
	category VARCHAR(30) NOT NULL, 
	action VARCHAR(80) NOT NULL, 
	entity_type VARCHAR(60), 
	entity_id VARCHAR(60), 
	"before" JSON, 
	"after" JSON, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_audit_logs PRIMARY KEY (id), 
	CONSTRAINT fk_audit_logs_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
);
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.212279','CONFIG','contract_spec.save','contract_spec','XAUUSD@default','null','{"symbol": "XAUUSD", "profile": "default", "account_id": null, "exists": true, "verification": "USER_VERIFIED", "source": "FIXTURE spec (v1.0.0 upgrade test)", "verified_at": "2026-12-22T10:13:03.209165+00:00", "provider_source": null, "provider_verified_at": null, "account_currency": "USD", "tick_value_currency": null, "unit": "LOT", "unit_is_saved": true, "contract_size": "100", "tick_size": "0.01", "tick_value": "1", "min_volume": "0.01", "volume_step": "0.01", "max_volume": "50", "leverage": "100", "margin_rate": null, "spread": null, "commission_per_lot_side": null, "grams_per_unit": null, "purity": null, "cross_currency": false, "fx_rate": null, "conversion_missing": false, "missing_for_sizing": [], "missing_for_margin": []}','a32b485c8ba24f9b8189ac6024e347bd');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.228750','CONFIG','setting.save','app_setting','manual_quotes','{"v": null}','{"v": {"XAUUSD": {"bid": "2650.0", "ask": "2650.3", "source": "FIXTURE quote", "as_of": "2026-12-22T10:13:03.227095+00:00"}}}','ad6191095a2f49119a5b58ec5bf79cb8');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.264481','CONFIG','account.create','trading_account','d50b74af-b06e-4820-b439-d818a5ca7bb7',NULL,'{"alias": "Paper v1", "type": "PAPER"}','a6f43fb1e4764e519d4b924f2b541366');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.347731','CONFIG','risk.draft.save','risk_configuration',NULL,'null','{"risk_per_trade": "1", "daily_loss_limit": "3", "weekly_loss_limit": "6", "monthly_loss_limit": null, "maximum_drawdown": "15", "aggregate_risk_limit": null, "maximum_positions": 3, "maximum_leverage": null, "consecutive_loss_limit": null}','5afaffc770b344ebb03ba0743727e32a');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.357749','CONFIG','risk.confirm','risk_configuration',NULL,NULL,'{"risk_per_trade": "1.0000000000", "daily_loss_limit": "3.0000000000", "weekly_loss_limit": "6.0000000000", "monthly_loss_limit": "None", "maximum_drawdown": "15.0000000000", "aggregate_risk_limit": "None", "maximum_positions": "3", "maximum_leverage": "None", "consecutive_loss_limit": "None"}','1f14ed0528754818b613965a44c5956e');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.384699','TRADING','order.paper','order','b9af1c41-30a3-42ff-af6c-1038e7690dc0',NULL,'{"id": "b9af1c41-30a3-42ff-af6c-1038e7690dc0", "account_id": "d50b74af-b06e-4820-b439-d818a5ca7bb7", "symbol": "XAUUSD", "side": "BUY", "order_type": "MARKET", "volume": "0.1", "requested_price": null, "executed_price": "2650.3", "stop_loss": "2645", "take_profit": "2670", "status": "FILLED", "mode": "PAPER", "reason": null, "idempotency_key": "v100-order-1", "position_id": "77c18cab-e478-4826-9333-52e437f1c6de", "created_at": "2026-12-22T10:13:03.378968+00:00", "filled_at": "2026-12-22T10:13:03.382001+00:00"}','6feeafc042b141448a383a256b1e54f4');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.399362','TRADING','order.paper','order','eec2b116-0d65-40a4-8056-4733510ed1b2',NULL,'{"id": "eec2b116-0d65-40a4-8056-4733510ed1b2", "account_id": "d50b74af-b06e-4820-b439-d818a5ca7bb7", "symbol": "XAUUSD", "side": "BUY", "order_type": "MARKET", "volume": "0.1", "requested_price": null, "executed_price": "2650.3", "stop_loss": "2645", "take_profit": "2670", "status": "FILLED", "mode": "PAPER", "reason": null, "idempotency_key": "v100-order-2", "position_id": "dc5c38fe-68e6-4fa7-a7e5-a929d0bd340e", "created_at": "2026-12-22T10:13:03.396677+00:00", "filled_at": "2026-12-22T10:13:03.398263+00:00"}','33a08daa7d9d455d94db7b0df537da2a');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.434059','CONFIG','setting.save','app_setting','manual_quotes','{"v": {"XAUUSD": {"bid": "2650.0", "ask": "2650.3", "source": "FIXTURE quote", "as_of": "2026-12-22T10:13:03.227095+00:00"}}}','{"v": {"XAUUSD": {"bid": "2655.0", "ask": "2655.3", "source": "FIXTURE quote", "as_of": "2026-12-22T10:13:03.432073+00:00"}}}','a5ab17e2f2c94fbb83e5cca99c0b83c3');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.444626','TRADING','position.close','position','dc5c38fe-68e6-4fa7-a7e5-a929d0bd340e',NULL,'{"reason": "MANUAL", "price": "2655.0", "pnl": "47.0000000000"}','18d43c107d5045e682ba8688627c6d3a');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.474652','CONFIG','strategy.version','strategy','2bdaade5-85d6-4148-a8e0-fe44edbd227e',NULL,'{"version": 2, "source_type": "VISUAL", "note": null}','947fde25cfc74d728bb477877f696f4d');
INSERT INTO "audit_logs" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.500972','CONFIG','dataset.create','market_dataset','fde3bae3-4bdd-4133-8f7b-3ec58a1a13f4',NULL,'{"symbol": "XAUUSD", "timeframe": "H1", "data_class": "DEMO", "data_sha256": "08a2c2c55271d0680cf35f4d3b7bfd5d6acc53d33cc234820b9889c154c1ef9e"}','97b9b37b0b794e9db354be64cfccf8aa');
CREATE TABLE "backtest_runs" (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	strategy_version_id CHAR(32), 
	symbol VARCHAR(40) NOT NULL, 
	timeframe VARCHAR(5) NOT NULL, 
	data_source VARCHAR(20) NOT NULL, 
	bar_count INTEGER NOT NULL, 
	config JSON NOT NULL, 
	summary JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	dataset_id CHAR(32), 
	data_class VARCHAR(10), 
	engine_version VARCHAR(20), 
	data_sha256 VARCHAR(64), 
	config_sha256 VARCHAR(64), 
	result_sha256 VARCHAR(64), 
	CONSTRAINT pk_backtest_runs PRIMARY KEY (id), 
	CONSTRAINT fk_backtest_runs_strategy_version_id_strategy_versions FOREIGN KEY(strategy_version_id) REFERENCES strategy_versions (id), 
	CONSTRAINT fk_backtest_runs_user_id_users FOREIGN KEY(user_id) REFERENCES users (id), 
	CONSTRAINT fk_backtest_runs_dataset_id_market_datasets FOREIGN KEY(dataset_id) REFERENCES market_datasets (id)
);
INSERT INTO "backtest_runs" VALUES('a4b6626c5aa943319dacf3f0975e1f18','e57d66339d354696a1896be7c73e250b','208cd88d81fd418d85d533cd15f2a8c2','XAUUSD','H1','DATASET',600,'{"request": {"strategy_version_id": "208cd88d-81fd-418d-85d5-33cd15f2a8c2", "symbol": "XAUUSD", "timeframe": "H1", "data_source": "DATASET", "dataset_id": "fde3bae3-4bdd-4133-8f7b-3ec58a1a13f4", "bars": 2000, "initial_capital": "100", "volume_lots": "0.01", "contract_size": "100", "tick_size": null, "tick_value": null, "leverage": null, "margin_rate": null, "use_saved_spec": false, "spec_profile": "default", "account_currency": null, "tick_value_currency": null, "fx_rate": null, "stop_out": true, "negative_balance_protection": false, "swap_long_per_lot_night": "0", "swap_short_per_lot_night": "0", "mc_method": "shuffle", "spread": "0.3", "slippage": "0", "commission_per_lot": "0", "oos_fraction": 0.3, "monte_carlo_runs": 50, "sizing": "fixed", "risk_pct": "1", "min_lot": "0.01", "lot_step": "0.01", "max_lot": "100"}, "engine_config": {"initial_capital": "100", "volume_lots": "0.01", "contract_size": "100", "spread": "0.3", "slippage": "0", "commission_per_lot": "0", "oos_fraction": 0.3, "monte_carlo_runs": 50, "seed": 7, "sizing": "fixed", "risk_pct": "1", "min_lot": "0.01", "lot_step": "0.01", "max_lot": "100", "tick_size": null, "tick_value": null, "leverage": null, "margin_rate": null, "spec_verified": false, "account_currency": null, "tick_value_currency": null, "fx_rate": null, "stop_out": true, "negative_balance_protection": false, "swap_long_per_lot_night": "0", "swap_short_per_lot_night": "0", "mc_method": "shuffle"}, "definition": {"schema_version": 1, "indicators": {"rsi": {"type": "rsi", "period": 14, "source": "close"}, "trend": {"type": "sma", "period": 200, "source": "close"}}, "entry_long": {"all": [{"op": "cross_above", "left": "rsi", "right": 30.0}, {"op": "gt", "left": "close", "right": "trend"}], "any": []}, "entry_short": null, "exit_long": {"all": [], "any": [{"op": "gt", "left": "rsi", "right": 65.0}]}, "exit_short": null, "stop_loss": {"type": "atr", "value": 1.5, "period": 14}, "take_profit": {"type": "r_multiple", "value": 1.5}, "trailing_stop": null, "exit_after_bars": null}}','{"metrics": {"total_trades": 0, "win_rate": null, "loss_rate": null, "net_profit": "0", "profit_factor": null, "expectancy": null, "average_win": null, "average_loss": null, "average_duration_bars": null, "max_drawdown": 0.0, "sharpe_ratio": null, "sharpe_method": "log equity returns per bar, annualised; undefined after equity reaches zero", "final_equity": "100.00", "return_pct": 0.0}, "in_sample": {"total_trades": 0, "win_rate": null, "loss_rate": null, "net_profit": "0", "profit_factor": null, "expectancy": null, "average_win": null, "average_loss": null, "average_duration_bars": null}, "out_of_sample": {"total_trades": 0, "win_rate": null, "loss_rate": null, "net_profit": "0", "profit_factor": null, "expectancy": null, "average_win": null, "average_loss": null, "average_duration_bars": null}, "monte_carlo": null, "warnings": ["Ran on synthetic DEMO candles - results say nothing about real market performance.", "Contract specification UNVERIFIED: money figures depend on unconfirmed broker values.", "Only 0 trades (< 100): not statistically significant."], "data_source": "DATASET", "data_class": "DEMO", "dataset_id": "fde3bae3-4bdd-4133-8f7b-3ec58a1a13f4", "is_demo": true, "bar_count": 600, "first_bar": "2026-01-01T00:00:00+00:00", "last_bar": "2026-01-25T23:00:00+00:00", "execution_model": "next_bar_open; stop-before-target when both touched in one bar", "contract_spec": {"source": "inline", "verification": "UNVERIFIED"}, "sizing": {"mode": "fixed", "risk_pct": null, "min_lot": "0.01", "lot_step": "0.01"}}','2026-12-22 10:13:03.533966','fde3bae34bdd41338f7b3ec58a1a13f4','DEMO','1.5.0','08a2c2c55271d0680cf35f4d3b7bfd5d6acc53d33cc234820b9889c154c1ef9e','06a0b074dde4986455b91c4061c9c698dc4727d38d52c9bba987f2ab3aef78d8','aa17434ffa4dd3bbacc98b82c5f5a5bdda9abbbee82f2c29e7ce22c7ff71096c');
CREATE TABLE "contract_specs" (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	symbol VARCHAR(40) NOT NULL, 
	account_currency VARCHAR(10), 
	contract_size NUMERIC(28, 10), 
	tick_size NUMERIC(28, 10), 
	tick_value NUMERIC(28, 10), 
	min_volume NUMERIC(28, 10), 
	volume_step NUMERIC(28, 10), 
	max_volume NUMERIC(28, 10), 
	leverage NUMERIC(28, 10), 
	margin_rate NUMERIC(28, 10), 
	spread NUMERIC(28, 10), 
	commission_per_lot_side NUMERIC(28, 10), 
	verification VARCHAR(20) NOT NULL, 
	source TEXT, 
	verified_at DATETIME, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	profile VARCHAR(60) DEFAULT 'default' NOT NULL, 
	account_id CHAR(32), 
	unit VARCHAR(10) DEFAULT 'LOT' NOT NULL, 
	grams_per_unit NUMERIC(28, 10), 
	purity NUMERIC(28, 10), 
	tick_value_currency VARCHAR(10), 
	provider_source TEXT, 
	provider_verified_at DATETIME, 
	CONSTRAINT pk_contract_specs PRIMARY KEY (id), 
	CONSTRAINT fk_contract_specs_user_id_users FOREIGN KEY(user_id) REFERENCES users (id), 
	CONSTRAINT uq_contract_specs_user_symbol_profile UNIQUE (user_id, symbol, profile), 
	CONSTRAINT fk_contract_specs_account_id_trading_accounts FOREIGN KEY(account_id) REFERENCES trading_accounts (id)
);
INSERT INTO "contract_specs" VALUES('c024c02d282040c592feb9ed2b3d28ff','e57d66339d354696a1896be7c73e250b','XAUUSD','USD',100,0.01,1,0.01,0.01,50,100,NULL,NULL,NULL,'USER_VERIFIED','FIXTURE spec (v1.0.0 upgrade test)','2026-12-22 10:13:03.209165','2026-12-22 10:13:03.210458','2026-12-22 10:13:03.210464','default',NULL,'LOT',NULL,NULL,NULL,NULL,NULL);
CREATE TABLE fx_rates (
	user_id CHAR(32) NOT NULL, 
	base VARCHAR(10) NOT NULL, 
	quote VARCHAR(10) NOT NULL, 
	rate NUMERIC(28, 10) NOT NULL, 
	source TEXT NOT NULL, 
	origin VARCHAR(20) NOT NULL, 
	as_of DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_fx_rates PRIMARY KEY (id), 
	CONSTRAINT fk_fx_rates_user_id_users FOREIGN KEY(user_id) REFERENCES users (id), 
	CONSTRAINT uq_fx_rates_user_pair UNIQUE (user_id, base, quote)
);
CREATE TABLE instruments (
	symbol VARCHAR(40) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	market VARCHAR(20) NOT NULL, 
	category VARCHAR(30) NOT NULL, 
	quote_currency VARCHAR(10) NOT NULL, 
	base_currency VARCHAR(10), 
	precision INTEGER, 
	contract_size NUMERIC(28, 10), 
	minimum_volume NUMERIC(28, 10), 
	volume_step NUMERIC(28, 10), 
	tick_size NUMERIC(28, 10), 
	source_metadata JSON, 
	id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	CONSTRAINT pk_instruments PRIMARY KEY (id), 
	CONSTRAINT uq_instruments_symbol UNIQUE (symbol)
);
INSERT INTO "instruments" VALUES('XAUUSD','Gold Spot / US Dollar','GLOBAL','SPOT_GOLD','USD','XAU',NULL,NULL,NULL,NULL,NULL,'{"origin": "catalog"}','062a4115602f502aaaea63656ee42e48','2026-12-22 10:13:03.372823','2026-12-22 10:13:03.372831');
CREATE TABLE ledger_entries (
	account_id CHAR(32) NOT NULL, 
	occurred_at DATETIME NOT NULL, 
	entry_type VARCHAR(20) NOT NULL, 
	amount NUMERIC(28, 10) NOT NULL, 
	currency VARCHAR(10) NOT NULL, 
	data_source VARCHAR(20) NOT NULL, 
	verification VARCHAR(20) NOT NULL, 
	reference VARCHAR(120), 
	payment_method VARCHAR(60), 
	provider VARCHAR(120), 
	note TEXT, 
	position_id CHAR(32), 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_ledger_entries PRIMARY KEY (id), 
	CONSTRAINT fk_ledger_entries_account_id_trading_accounts FOREIGN KEY(account_id) REFERENCES trading_accounts (id), 
	CONSTRAINT fk_ledger_entries_position_id_positions FOREIGN KEY(position_id) REFERENCES positions (id)
);
INSERT INTO "ledger_entries" VALUES('d50b74afb06e4820b439d818a5ca7bb7','2026-12-22 10:13:03.265505','DEPOSIT',10000,'USD','PAPER','UNVERIFIED','virtual starting balance',NULL,NULL,'paper money - not real',NULL,'8c2de67206f74ac1b99874c6946fd42c');
INSERT INTO "ledger_entries" VALUES('d50b74afb06e4820b439d818a5ca7bb7','2026-12-22 10:13:03.445032','TRADE_PNL',47,'USD','PAPER','UNVERIFIED','position dc5c38fe-68e6-4fa7-a7e5-a929d0bd340e',NULL,NULL,NULL,'dc5c38fe68e64fa7a7e5a929d0bd340e','46429a3bb0eb4c6ab81139cec82784c8');
CREATE TABLE market_candles (
	dataset_id CHAR(32) NOT NULL, 
	t DATETIME NOT NULL, 
	o NUMERIC(28, 10) NOT NULL, 
	h NUMERIC(28, 10) NOT NULL, 
	l NUMERIC(28, 10) NOT NULL, 
	c NUMERIC(28, 10) NOT NULL, 
	CONSTRAINT pk_market_candles PRIMARY KEY (dataset_id, t), 
	CONSTRAINT fk_market_candles_dataset_id_market_datasets FOREIGN KEY(dataset_id) REFERENCES market_datasets (id) ON DELETE CASCADE
);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 00:00:00.000000',2650,2666.52,2643.62,2663.46);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 01:00:00.000000',2663.46,2666.87,2657.6,2659.31);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 02:00:00.000000',2659.31,2664.73,2659.26,2663.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 03:00:00.000000',2663.01,2667.52,2656.56,2657.91);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 04:00:00.000000',2657.91,2661.92,2650.08,2650.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 05:00:00.000000',2650.71,2651.56,2644.33,2645.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 06:00:00.000000',2645.29,2646.68,2644.23,2645.67);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 07:00:00.000000',2645.67,2649.81,2638.15,2639.91);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 08:00:00.000000',2639.91,2644.72,2636.18,2641.25);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 09:00:00.000000',2641.25,2644.17,2639.19,2642.04);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 10:00:00.000000',2642.04,2650.28,2633.14,2646.49);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 11:00:00.000000',2646.49,2653.29,2634.1,2634.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 12:00:00.000000',2634.74,2639.88,2629.77,2638.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 13:00:00.000000',2638.03,2639.62,2625.91,2628.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 14:00:00.000000',2628.94,2633.05,2625.68,2631.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 15:00:00.000000',2631.01,2631.06,2616.71,2617.1);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 16:00:00.000000',2617.1,2621.18,2610.49,2610.62);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 17:00:00.000000',2610.62,2616.24,2596.3,2597.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 18:00:00.000000',2597.81,2602.02,2583.53,2586.16);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 19:00:00.000000',2586.16,2589.12,2570.84,2576.8);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 20:00:00.000000',2576.8,2577.76,2572.75,2577.3);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 21:00:00.000000',2577.3,2580.71,2567.69,2571.06);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 22:00:00.000000',2571.06,2576.15,2566.23,2571.85);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-01 23:00:00.000000',2571.85,2576.3,2568.55,2570.39);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 00:00:00.000000',2570.39,2581.9,2565.7,2577.97);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 01:00:00.000000',2577.97,2579.31,2571.45,2574.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 02:00:00.000000',2574.57,2582.67,2571.01,2577.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 03:00:00.000000',2577.74,2579.08,2574.63,2577.95);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 04:00:00.000000',2577.95,2583.4,2572.8,2579.25);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 05:00:00.000000',2579.25,2592.14,2577.4,2588.58);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 06:00:00.000000',2588.58,2593.94,2586.48,2591.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 07:00:00.000000',2591.6,2593.14,2584.6,2585.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 08:00:00.000000',2585.03,2597.72,2583.79,2596.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 09:00:00.000000',2596.6,2604.37,2594.81,2602.45);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 10:00:00.000000',2602.45,2603.67,2595.33,2597.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 11:00:00.000000',2597.53,2601.85,2594.75,2600.45);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 12:00:00.000000',2600.45,2601.75,2596.87,2600.62);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 13:00:00.000000',2600.62,2602.37,2596.91,2597.87);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 14:00:00.000000',2597.87,2603.12,2595.72,2599.78);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 15:00:00.000000',2599.78,2610.16,2597.79,2607.14);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 16:00:00.000000',2607.14,2609.72,2603.37,2604.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 17:00:00.000000',2604.24,2606.71,2603.46,2605.09);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 18:00:00.000000',2605.09,2607.37,2602.09,2603.26);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 19:00:00.000000',2603.26,2604.68,2601.95,2603.48);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 20:00:00.000000',2603.48,2614.04,2601.12,2611.14);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 21:00:00.000000',2611.14,2615.84,2610.95,2614.98);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 22:00:00.000000',2614.98,2619.31,2606.7,2609.48);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-02 23:00:00.000000',2609.48,2610.93,2596.03,2597.36);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 00:00:00.000000',2597.36,2606.21,2596.28,2603.14);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 01:00:00.000000',2603.14,2605.76,2586.22,2588.91);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 02:00:00.000000',2588.91,2589.07,2581.19,2585.93);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 03:00:00.000000',2585.93,2609.11,2581.53,2600.36);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 04:00:00.000000',2600.36,2602.21,2581.24,2583.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 05:00:00.000000',2583.6,2585.6,2568.17,2570.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 06:00:00.000000',2570.24,2573.43,2566.26,2573.4);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 07:00:00.000000',2573.4,2578.53,2563.97,2572.89);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 08:00:00.000000',2572.89,2573.93,2564.73,2565.86);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 09:00:00.000000',2565.86,2566.33,2552.4,2558.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 10:00:00.000000',2558.76,2562.57,2554.85,2557.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 11:00:00.000000',2557.29,2557.87,2555.59,2556.93);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 12:00:00.000000',2556.93,2563.06,2551.17,2562.51);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 13:00:00.000000',2562.51,2565.92,2561.07,2562.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 14:00:00.000000',2562.74,2567.1,2559.56,2560.99);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 15:00:00.000000',2560.99,2564.42,2560.11,2561.47);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 16:00:00.000000',2561.47,2562.92,2555.55,2560.39);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 17:00:00.000000',2560.39,2560.54,2547.25,2550.65);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 18:00:00.000000',2550.65,2557.23,2548.33,2555.23);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 19:00:00.000000',2555.23,2557.72,2546.22,2548.43);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 20:00:00.000000',2548.43,2551.48,2548.38,2549.7);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 21:00:00.000000',2549.7,2559.16,2546.37,2558.23);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 22:00:00.000000',2558.23,2564.85,2557.89,2562);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-03 23:00:00.000000',2562,2569.25,2556.36,2566.43);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 00:00:00.000000',2566.43,2572.14,2561.82,2569.41);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 01:00:00.000000',2569.41,2571.7,2564.04,2567.51);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 02:00:00.000000',2567.51,2573.52,2550.91,2552.92);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 03:00:00.000000',2552.92,2557.38,2548.45,2550.39);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 04:00:00.000000',2550.39,2553.11,2546.78,2551.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 05:00:00.000000',2551.71,2556.72,2539.61,2542.23);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 06:00:00.000000',2542.23,2551.27,2540.71,2551.12);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 07:00:00.000000',2551.12,2554.05,2543.43,2549.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 08:00:00.000000',2549.81,2552.03,2540.67,2541.28);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 09:00:00.000000',2541.28,2548.09,2540.61,2547.84);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 10:00:00.000000',2547.84,2558.17,2545.3,2554.52);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 11:00:00.000000',2554.52,2563.25,2552.25,2563.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 12:00:00.000000',2563.01,2575.51,2560.05,2573.08);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 13:00:00.000000',2573.08,2573.58,2568.41,2569.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 14:00:00.000000',2569.05,2570.41,2568.81,2570.34);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 15:00:00.000000',2570.34,2572.63,2558.45,2565.38);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 16:00:00.000000',2565.38,2569.1,2563.27,2568.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 17:00:00.000000',2568.71,2571.19,2566.46,2571.09);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 18:00:00.000000',2571.09,2572.42,2563.11,2565.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 19:00:00.000000',2565.57,2588.47,2564.46,2584);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 20:00:00.000000',2584,2588.04,2579.55,2585.84);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 21:00:00.000000',2585.84,2586.29,2577.17,2578.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 22:00:00.000000',2578.74,2587.31,2575.82,2586.66);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-04 23:00:00.000000',2586.66,2588.76,2579.43,2580.43);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 00:00:00.000000',2580.43,2587.3,2579.67,2585.35);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 01:00:00.000000',2585.35,2591.04,2572.85,2573.69);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 02:00:00.000000',2573.69,2573.87,2564.52,2567.72);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 03:00:00.000000',2567.72,2571.9,2565.24,2570.12);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 04:00:00.000000',2570.12,2573.45,2556.94,2560.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 05:00:00.000000',2560.05,2562.48,2555.03,2555.64);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 06:00:00.000000',2555.64,2556.9,2542.48,2546.04);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 07:00:00.000000',2546.04,2549.39,2542.11,2546.63);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 08:00:00.000000',2546.63,2548.43,2541.05,2543.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 09:00:00.000000',2543.57,2544.41,2527.14,2529.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 10:00:00.000000',2529.94,2539.34,2521.48,2534.66);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 11:00:00.000000',2534.66,2548.77,2533.71,2545.02);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 12:00:00.000000',2545.02,2549.14,2536.81,2539.39);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 13:00:00.000000',2539.39,2542,2531.95,2538.07);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 14:00:00.000000',2538.07,2542.75,2529.22,2533.7);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 15:00:00.000000',2533.7,2539.33,2530.79,2539.13);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 16:00:00.000000',2539.13,2548.67,2537.87,2546.21);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 17:00:00.000000',2546.21,2547.9,2540.17,2544.37);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 18:00:00.000000',2544.37,2546.77,2538.81,2542.65);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 19:00:00.000000',2542.65,2552.28,2539.47,2547.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 20:00:00.000000',2547.88,2553.37,2547.14,2551.35);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 21:00:00.000000',2551.35,2553.69,2541.18,2542.09);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 22:00:00.000000',2542.09,2558.39,2541.06,2557.2);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-05 23:00:00.000000',2557.2,2560.88,2555.84,2558.82);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 00:00:00.000000',2558.82,2562.39,2549.63,2552.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 01:00:00.000000',2552.01,2558.27,2544.89,2556.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 02:00:00.000000',2556.05,2556.75,2552.46,2555.06);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 03:00:00.000000',2555.06,2562.08,2553.49,2559.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 04:00:00.000000',2559.88,2565.13,2556.55,2563.2);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 05:00:00.000000',2563.2,2563.75,2562.1,2562.73);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 06:00:00.000000',2562.73,2571.26,2562.31,2569.36);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 07:00:00.000000',2569.36,2575.34,2566.83,2573.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 08:00:00.000000',2573.03,2573.74,2566.57,2568.41);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 09:00:00.000000',2568.41,2572.08,2562.5,2567.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 10:00:00.000000',2567.05,2583.31,2562.94,2582.63);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 11:00:00.000000',2582.63,2585.54,2576.98,2578.83);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 12:00:00.000000',2578.83,2588.46,2576.14,2587.14);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 13:00:00.000000',2587.14,2591.08,2579.88,2582.12);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 14:00:00.000000',2582.12,2587.82,2579.75,2581.84);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 15:00:00.000000',2581.84,2584.21,2576.59,2583.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 16:00:00.000000',2583.71,2587.05,2577.01,2581.87);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 17:00:00.000000',2581.87,2602.77,2579.77,2595.87);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 18:00:00.000000',2595.87,2601.9,2581.34,2583.93);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 19:00:00.000000',2583.93,2586.03,2577.72,2583);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 20:00:00.000000',2583,2584.42,2574.92,2583);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 21:00:00.000000',2583,2585.06,2579.11,2582.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 22:00:00.000000',2582.88,2584.26,2574.75,2576.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-06 23:00:00.000000',2576.03,2577.44,2568.12,2570.65);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 00:00:00.000000',2570.65,2576.72,2569.03,2575.56);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 01:00:00.000000',2575.56,2580.26,2568.47,2578.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 02:00:00.000000',2578.33,2580.25,2566.05,2568.99);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 03:00:00.000000',2568.99,2572.59,2563.99,2569.96);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 04:00:00.000000',2569.96,2572.46,2563.53,2564.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 05:00:00.000000',2564.88,2572.5,2562.37,2569.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 06:00:00.000000',2569.81,2574.9,2568.31,2574.64);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 07:00:00.000000',2574.64,2582.29,2570.99,2571.2);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 08:00:00.000000',2571.2,2574.56,2568.17,2568.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 09:00:00.000000',2568.81,2570.22,2561.14,2561.64);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 10:00:00.000000',2561.64,2563.78,2560.79,2561.68);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 11:00:00.000000',2561.68,2567.71,2547.59,2551.25);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 12:00:00.000000',2551.25,2559.83,2549.07,2559.82);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 13:00:00.000000',2559.82,2571.98,2558.37,2564.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 14:00:00.000000',2564.6,2567.49,2554.98,2557.15);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 15:00:00.000000',2557.15,2561.69,2551.02,2561.2);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 16:00:00.000000',2561.2,2562.83,2560.47,2561.9);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 17:00:00.000000',2561.9,2565.34,2552.28,2554.86);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 18:00:00.000000',2554.86,2555.83,2552.84,2554.68);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 19:00:00.000000',2554.68,2556.15,2547.72,2551.63);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 20:00:00.000000',2551.63,2567.95,2548.17,2564.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 21:00:00.000000',2564.33,2566.88,2555.08,2556.07);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 22:00:00.000000',2556.07,2565.76,2554.86,2564.15);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-07 23:00:00.000000',2564.15,2582.74,2559.38,2581.26);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 00:00:00.000000',2581.26,2588.82,2578.57,2587.78);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 01:00:00.000000',2587.78,2592.32,2584.83,2590.37);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 02:00:00.000000',2590.37,2601.93,2588.76,2601.14);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 03:00:00.000000',2601.14,2601.38,2590.65,2599.11);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 04:00:00.000000',2599.11,2603.16,2579.62,2584);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 05:00:00.000000',2584,2589.99,2573.33,2573.62);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 06:00:00.000000',2573.62,2583.41,2571.69,2581.22);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 07:00:00.000000',2581.22,2593.57,2578.49,2593.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 08:00:00.000000',2593.53,2606.42,2593.2,2600.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 09:00:00.000000',2600.71,2611.1,2592.84,2607.21);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 10:00:00.000000',2607.21,2609.22,2602.42,2602.91);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 11:00:00.000000',2602.91,2603.3,2599.55,2602.87);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 12:00:00.000000',2602.87,2607.93,2597.28,2606.78);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 13:00:00.000000',2606.78,2612.62,2602.09,2603.21);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 14:00:00.000000',2603.21,2605.64,2598.21,2602.42);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 15:00:00.000000',2602.42,2607.5,2601.16,2604.61);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 16:00:00.000000',2604.61,2608.94,2596.81,2608.91);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 17:00:00.000000',2608.91,2609.75,2598.69,2598.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 18:00:00.000000',2598.94,2603.47,2591.8,2593.82);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 19:00:00.000000',2593.82,2596.88,2582.21,2589.38);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 20:00:00.000000',2589.38,2592.05,2588.7,2591.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 21:00:00.000000',2591.05,2603.62,2586.91,2600.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 22:00:00.000000',2600.57,2609.82,2600.18,2607.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-08 23:00:00.000000',2607.88,2609.36,2594.7,2598.68);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 00:00:00.000000',2598.68,2600.24,2595.72,2599.96);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 01:00:00.000000',2599.96,2600.12,2582.98,2586.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 02:00:00.000000',2586.94,2587.95,2584.74,2587.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 03:00:00.000000',2587.53,2591.57,2585.74,2590.92);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 04:00:00.000000',2590.92,2595.32,2590.46,2593.52);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 05:00:00.000000',2593.52,2595.33,2591.56,2593.75);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 06:00:00.000000',2593.75,2601.2,2588.2,2600.85);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 07:00:00.000000',2600.85,2610.74,2595.96,2606.09);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 08:00:00.000000',2606.09,2607.82,2603.58,2604.5);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 09:00:00.000000',2604.5,2620.03,2600.76,2619);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 10:00:00.000000',2619,2625.85,2617.1,2625.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 11:00:00.000000',2625.27,2631.21,2619.67,2628.66);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 12:00:00.000000',2628.66,2637.62,2626.89,2637.48);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 13:00:00.000000',2637.48,2638.26,2632.16,2633.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 14:00:00.000000',2633.03,2638.15,2630.42,2636.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 15:00:00.000000',2636.33,2637.11,2626.03,2627.16);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 16:00:00.000000',2627.16,2627.82,2620.83,2620.95);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 17:00:00.000000',2620.95,2621.26,2607.09,2609.35);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 18:00:00.000000',2609.35,2612.77,2607.62,2607.99);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 19:00:00.000000',2607.99,2610.45,2604.36,2606.54);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 20:00:00.000000',2606.54,2609.15,2606.14,2607.44);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 21:00:00.000000',2607.44,2608.45,2597.94,2599.9);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 22:00:00.000000',2599.9,2608.78,2596.16,2608.15);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-09 23:00:00.000000',2608.15,2609.31,2602.04,2605.85);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 00:00:00.000000',2605.85,2607.96,2597.85,2601.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 01:00:00.000000',2601.27,2609.12,2594.56,2595.1);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 02:00:00.000000',2595.1,2601.5,2592,2599.41);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 03:00:00.000000',2599.41,2603,2591.33,2601.95);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 04:00:00.000000',2601.95,2605.67,2598.29,2599.9);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 05:00:00.000000',2599.9,2616.06,2596.79,2607.69);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 06:00:00.000000',2607.69,2610.77,2602.43,2604.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 07:00:00.000000',2604.94,2607.86,2590.6,2594.55);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 08:00:00.000000',2594.55,2602.9,2592.24,2600.56);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 09:00:00.000000',2600.56,2604.41,2599.51,2603);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 10:00:00.000000',2603,2608.94,2599.84,2602.44);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 11:00:00.000000',2602.44,2605,2590.74,2597.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 12:00:00.000000',2597.01,2598.76,2594.81,2594.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 13:00:00.000000',2594.94,2595.54,2589.49,2592.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 14:00:00.000000',2592.05,2599.99,2587.68,2594.23);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 15:00:00.000000',2594.23,2602.31,2592.36,2598.68);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 16:00:00.000000',2598.68,2600.6,2581.2,2583.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 17:00:00.000000',2583.76,2587.87,2571.54,2572.79);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 18:00:00.000000',2572.79,2581.98,2572.31,2581.46);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 19:00:00.000000',2581.46,2586.98,2578.67,2586.08);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 20:00:00.000000',2586.08,2592.5,2584.7,2588.54);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 21:00:00.000000',2588.54,2588.72,2583.25,2585.86);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 22:00:00.000000',2585.86,2591.15,2584.62,2589.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-10 23:00:00.000000',2589.57,2593.66,2587.25,2591.06);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 00:00:00.000000',2591.06,2599.66,2587.35,2597.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 01:00:00.000000',2597.53,2608.13,2592.29,2601.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 02:00:00.000000',2601.29,2605.86,2596.19,2597.02);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 03:00:00.000000',2597.02,2599.8,2585.6,2588.93);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 04:00:00.000000',2588.93,2599.79,2588.47,2598.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 05:00:00.000000',2598.27,2605.6,2596.78,2599.16);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 06:00:00.000000',2599.16,2612.49,2598.35,2609.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 07:00:00.000000',2609.6,2609.89,2606.64,2609.5);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 08:00:00.000000',2609.5,2616.08,2607.27,2611.63);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 09:00:00.000000',2611.63,2620.05,2607.5,2617.92);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 10:00:00.000000',2617.92,2622.63,2617.31,2620.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 11:00:00.000000',2620.27,2622.12,2613.95,2621.86);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 12:00:00.000000',2621.86,2630.51,2620.67,2630.13);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 13:00:00.000000',2630.13,2635.16,2617.42,2619.19);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 14:00:00.000000',2619.19,2621.78,2618.87,2621.55);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 15:00:00.000000',2621.55,2628.11,2616.82,2627.99);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 16:00:00.000000',2627.99,2628.94,2624.4,2626.69);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 17:00:00.000000',2626.69,2631.97,2625.65,2631.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 18:00:00.000000',2631.33,2633.79,2626.86,2629.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 19:00:00.000000',2629.33,2632.14,2619.15,2620.78);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 20:00:00.000000',2620.78,2622.74,2616.91,2617.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 21:00:00.000000',2617.74,2626.76,2616.07,2625.43);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 22:00:00.000000',2625.43,2626.64,2620.18,2624.87);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-11 23:00:00.000000',2624.87,2629,2616.33,2626.04);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 00:00:00.000000',2626.04,2627.86,2615.44,2617.36);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 01:00:00.000000',2617.36,2617.76,2612.19,2614.89);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 02:00:00.000000',2614.89,2618.18,2611.21,2611.45);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 03:00:00.000000',2611.45,2613.35,2606.05,2608.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 04:00:00.000000',2608.71,2609.14,2595.81,2598.09);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 05:00:00.000000',2598.09,2617.48,2596.77,2612.52);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 06:00:00.000000',2612.52,2615.11,2612.18,2614.08);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 07:00:00.000000',2614.08,2616.8,2610.78,2611.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 08:00:00.000000',2611.76,2619.15,2607.92,2616.46);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 09:00:00.000000',2616.46,2619.47,2613.21,2617.51);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 10:00:00.000000',2617.51,2618.48,2611.89,2614.49);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 11:00:00.000000',2614.49,2616.76,2605.12,2611.54);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 12:00:00.000000',2611.54,2615.21,2610.78,2610.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 13:00:00.000000',2610.81,2616.41,2604.34,2610.56);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 14:00:00.000000',2610.56,2616.94,2607.33,2613.1);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 15:00:00.000000',2613.1,2620.85,2610.58,2614.8);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 16:00:00.000000',2614.8,2618.49,2599.31,2602.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 17:00:00.000000',2602.76,2606.1,2593.59,2596.8);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 18:00:00.000000',2596.8,2607.71,2596.35,2606.56);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 19:00:00.000000',2606.56,2606.9,2594.85,2603.2);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 20:00:00.000000',2603.2,2606.03,2602.3,2603.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 21:00:00.000000',2603.6,2608.25,2598.81,2606.62);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 22:00:00.000000',2606.62,2607.02,2590.16,2591.48);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-12 23:00:00.000000',2591.48,2593.54,2587.01,2589.37);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 00:00:00.000000',2589.37,2589.99,2573.14,2574.95);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 01:00:00.000000',2574.95,2576.96,2563.82,2569.36);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 02:00:00.000000',2569.36,2571.07,2564.71,2567.32);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 03:00:00.000000',2567.32,2572.3,2560.84,2569.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 04:00:00.000000',2569.81,2572.16,2560.78,2562.73);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 05:00:00.000000',2562.73,2563.87,2548.39,2554.47);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 06:00:00.000000',2554.47,2560.95,2551.78,2559.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 07:00:00.000000',2559.01,2568.73,2552.27,2561.5);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 08:00:00.000000',2561.5,2563.58,2551.07,2555.07);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 09:00:00.000000',2555.07,2556.9,2550.24,2550.65);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 10:00:00.000000',2550.65,2562.73,2548.76,2560.79);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 11:00:00.000000',2560.79,2563.15,2551.06,2552.13);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 12:00:00.000000',2552.13,2564.09,2551.07,2559.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 13:00:00.000000',2559.33,2565.77,2556.81,2558.43);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 14:00:00.000000',2558.43,2561.96,2550.93,2555.21);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 15:00:00.000000',2555.21,2558.86,2551.88,2558.86);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 16:00:00.000000',2558.86,2561.63,2556.19,2557.1);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 17:00:00.000000',2557.1,2557.2,2546.6,2551.93);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 18:00:00.000000',2551.93,2560.28,2547.41,2556.4);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 19:00:00.000000',2556.4,2562.96,2552.35,2557.14);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 20:00:00.000000',2557.14,2559.73,2546.05,2547.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 21:00:00.000000',2547.57,2549.31,2539.41,2544.62);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 22:00:00.000000',2544.62,2550.68,2542.36,2543.52);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-13 23:00:00.000000',2543.52,2544.65,2533.47,2538.59);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 00:00:00.000000',2538.59,2547.45,2536.19,2545.43);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 01:00:00.000000',2545.43,2549.26,2533.93,2537.58);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 02:00:00.000000',2537.58,2548.89,2532.35,2547.67);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 03:00:00.000000',2547.67,2553.18,2544.01,2546.26);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 04:00:00.000000',2546.26,2553.36,2541.66,2543.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 05:00:00.000000',2543.88,2549.93,2540.9,2549.39);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 06:00:00.000000',2549.39,2549.69,2543,2547.68);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 07:00:00.000000',2547.68,2554.1,2546.86,2548.66);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 08:00:00.000000',2548.66,2551.51,2544.07,2550.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 09:00:00.000000',2550.29,2556.62,2549.06,2555.75);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 10:00:00.000000',2555.75,2559.84,2548.17,2550.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 11:00:00.000000',2550.29,2553.51,2545.68,2551.73);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 12:00:00.000000',2551.73,2554.77,2548.6,2553.19);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 13:00:00.000000',2553.19,2555.9,2549.81,2553.39);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 14:00:00.000000',2553.39,2558.2,2548.56,2548.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 15:00:00.000000',2548.74,2551.72,2539.57,2541.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 16:00:00.000000',2541.57,2543.37,2541.4,2542.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 17:00:00.000000',2542.29,2545.98,2536.02,2536.92);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 18:00:00.000000',2536.92,2536.95,2531.89,2535.73);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 19:00:00.000000',2535.73,2543.17,2532.6,2533.85);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 20:00:00.000000',2533.85,2537.08,2527.69,2530);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 21:00:00.000000',2530,2533.28,2518.62,2520.64);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 22:00:00.000000',2520.64,2523.58,2511.77,2516.75);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-14 23:00:00.000000',2516.75,2517.86,2515.61,2515.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 00:00:00.000000',2515.94,2517.57,2505.89,2506.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 01:00:00.000000',2506.6,2506.95,2494.79,2499.82);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 02:00:00.000000',2499.82,2499.85,2494.63,2495.08);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 03:00:00.000000',2495.08,2499.41,2493.06,2498.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 04:00:00.000000',2498.88,2499.3,2491.62,2493.5);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 05:00:00.000000',2493.5,2497.83,2487.18,2491.52);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 06:00:00.000000',2491.52,2493.45,2485.53,2487.82);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 07:00:00.000000',2487.82,2492.42,2481.34,2483.87);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 08:00:00.000000',2483.87,2491.1,2473.88,2475.07);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 09:00:00.000000',2475.07,2477.24,2462.91,2465.16);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 10:00:00.000000',2465.16,2469.4,2463.41,2465.66);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 11:00:00.000000',2465.66,2472.37,2462.45,2472.06);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 12:00:00.000000',2472.06,2473.57,2460,2464.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 13:00:00.000000',2464.88,2468.69,2459.07,2459.83);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 14:00:00.000000',2459.83,2462.35,2455.76,2456.21);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 15:00:00.000000',2456.21,2461.99,2455.89,2459.46);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 16:00:00.000000',2459.46,2464.81,2445.85,2447.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 17:00:00.000000',2447.01,2453.38,2440.4,2450.09);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 18:00:00.000000',2450.09,2452.58,2441.61,2443.59);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 19:00:00.000000',2443.59,2448.36,2435.43,2442.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 20:00:00.000000',2442.05,2442.41,2438.07,2438.92);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 21:00:00.000000',2438.92,2452.52,2437.75,2448.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 22:00:00.000000',2448.88,2453.46,2445.6,2450.59);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-15 23:00:00.000000',2450.59,2451.42,2448.25,2449.07);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 00:00:00.000000',2449.07,2451.46,2429.67,2433.64);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 01:00:00.000000',2433.64,2440.12,2431.47,2437.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 02:00:00.000000',2437.53,2440.51,2420.61,2424.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 03:00:00.000000',2424.71,2432.22,2423.18,2430.75);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 04:00:00.000000',2430.75,2433.01,2427.19,2431.16);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 05:00:00.000000',2431.16,2436.15,2430.23,2435.42);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 06:00:00.000000',2435.42,2442.22,2427.46,2431.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 07:00:00.000000',2431.27,2433.07,2424.86,2426.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 08:00:00.000000',2426.76,2429.15,2420.71,2420.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 09:00:00.000000',2420.74,2429.97,2418.43,2429.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 10:00:00.000000',2429.81,2438.97,2427.82,2435.63);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 11:00:00.000000',2435.63,2437.96,2433.93,2435.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 12:00:00.000000',2435.33,2435.67,2428.93,2432.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 13:00:00.000000',2432.81,2435.99,2430.35,2435.19);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 14:00:00.000000',2435.19,2436.64,2423.46,2424.34);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 15:00:00.000000',2424.34,2428.54,2424.08,2428.15);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 16:00:00.000000',2428.15,2431.28,2424.5,2430.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 17:00:00.000000',2430.71,2431.56,2420.28,2423.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 18:00:00.000000',2423.29,2428.95,2416.29,2417.96);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 19:00:00.000000',2417.96,2425.94,2416.61,2424.06);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 20:00:00.000000',2424.06,2434.66,2421.04,2432.47);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 21:00:00.000000',2432.47,2435.61,2424.74,2426.67);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 22:00:00.000000',2426.67,2429.19,2421.11,2427.63);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-16 23:00:00.000000',2427.63,2437.66,2427.51,2435.98);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 00:00:00.000000',2435.98,2436.89,2433.3,2436.45);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 01:00:00.000000',2436.45,2442.37,2429.24,2441.06);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 02:00:00.000000',2441.06,2444.36,2430.2,2434.32);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 03:00:00.000000',2434.32,2438.34,2434.2,2437.55);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 04:00:00.000000',2437.55,2440.15,2434.79,2435.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 05:00:00.000000',2435.03,2440.41,2432.22,2437.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 06:00:00.000000',2437.27,2437.29,2422.85,2427.48);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 07:00:00.000000',2427.48,2428.03,2414.41,2418.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 08:00:00.000000',2418.27,2421.11,2415.33,2416.85);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 09:00:00.000000',2416.85,2416.9,2401.34,2402.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 10:00:00.000000',2402.81,2403.05,2388.99,2395.8);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 11:00:00.000000',2395.8,2402.92,2389.09,2399.87);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 12:00:00.000000',2399.87,2408.87,2397.46,2405.65);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 13:00:00.000000',2405.65,2411.62,2405.15,2409.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 14:00:00.000000',2409.6,2415.48,2408.58,2412.78);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 15:00:00.000000',2412.78,2417.04,2409.26,2416.92);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 16:00:00.000000',2416.92,2419.15,2409.16,2411.17);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 17:00:00.000000',2411.17,2411.44,2407.59,2408.7);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 18:00:00.000000',2408.7,2410.66,2398.71,2404.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 19:00:00.000000',2404.24,2405.75,2404.02,2405.32);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 20:00:00.000000',2405.32,2409.49,2401.22,2401.35);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 21:00:00.000000',2401.35,2403.59,2388.19,2395.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 22:00:00.000000',2395.24,2405.37,2389.85,2396.98);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-17 23:00:00.000000',2396.98,2400.68,2383.03,2388.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 00:00:00.000000',2388.76,2397.49,2384.44,2387);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 01:00:00.000000',2387,2400.32,2386.8,2398.12);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 02:00:00.000000',2398.12,2404.21,2396.68,2400.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 03:00:00.000000',2400.57,2401.49,2392.52,2393.21);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 04:00:00.000000',2393.21,2393.58,2383,2384.19);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 05:00:00.000000',2384.19,2398.4,2381.51,2392.65);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 06:00:00.000000',2392.65,2398.52,2391.52,2395.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 07:00:00.000000',2395.24,2395.33,2393.88,2395.28);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 08:00:00.000000',2395.28,2395.46,2391.41,2392.95);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 09:00:00.000000',2392.95,2394,2384.23,2390.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 10:00:00.000000',2390.71,2397.37,2387.73,2393.95);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 11:00:00.000000',2393.95,2396.6,2389.52,2392.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 12:00:00.000000',2392.53,2401.43,2391.8,2397.9);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 13:00:00.000000',2397.9,2408.97,2396.73,2406.12);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 14:00:00.000000',2406.12,2418.63,2404.72,2417.96);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 15:00:00.000000',2417.96,2425.19,2414.76,2421.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 16:00:00.000000',2421.33,2424.16,2415.99,2417.66);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 17:00:00.000000',2417.66,2419.13,2416.13,2417.51);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 18:00:00.000000',2417.51,2418.89,2409.66,2413.56);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 19:00:00.000000',2413.56,2415.65,2407.24,2407.98);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 20:00:00.000000',2407.98,2418.79,2406.16,2418.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 21:00:00.000000',2418.53,2422.26,2411.73,2413.56);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 22:00:00.000000',2413.56,2420.94,2412.52,2416.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-18 23:00:00.000000',2416.74,2428.91,2416.02,2426.28);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 00:00:00.000000',2426.28,2432.04,2425.19,2431.58);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 01:00:00.000000',2431.58,2431.66,2426.67,2430.38);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 02:00:00.000000',2430.38,2434.83,2420.91,2422.2);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 03:00:00.000000',2422.2,2433.34,2420.14,2432.39);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 04:00:00.000000',2432.39,2433.96,2415.14,2416.98);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 05:00:00.000000',2416.98,2417.91,2413.65,2414.47);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 06:00:00.000000',2414.47,2421.54,2414.02,2421.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 07:00:00.000000',2421.29,2424.24,2408.92,2412.06);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 08:00:00.000000',2412.06,2414.43,2409.67,2409.72);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 09:00:00.000000',2409.72,2410.09,2407.01,2409.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 10:00:00.000000',2409.29,2409.82,2399.62,2406.17);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 11:00:00.000000',2406.17,2412.62,2404.46,2407.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 12:00:00.000000',2407.74,2418.4,2402.41,2415.99);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 13:00:00.000000',2415.99,2417.85,2414.1,2417.44);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 14:00:00.000000',2417.44,2422.78,2413.03,2422.41);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 15:00:00.000000',2422.41,2425.35,2412.91,2413.38);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 16:00:00.000000',2413.38,2416.08,2406.83,2408.75);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 17:00:00.000000',2408.75,2422.62,2404.18,2419.1);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 18:00:00.000000',2419.1,2420.36,2418.04,2419.26);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 19:00:00.000000',2419.26,2428.83,2417.85,2426.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 20:00:00.000000',2426.57,2432.66,2425.27,2430.85);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 21:00:00.000000',2430.85,2438.43,2430.09,2431.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 22:00:00.000000',2431.27,2433.8,2423.57,2426.58);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-19 23:00:00.000000',2426.58,2430.16,2425.44,2425.5);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 00:00:00.000000',2425.5,2436.67,2423.87,2431.97);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 01:00:00.000000',2431.97,2434.81,2429.52,2430.73);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 02:00:00.000000',2430.73,2431.68,2423.09,2428.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 03:00:00.000000',2428.03,2440.87,2427.47,2438.23);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 04:00:00.000000',2438.23,2440.4,2433.9,2437.5);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 05:00:00.000000',2437.5,2437.89,2431.23,2431.33);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 06:00:00.000000',2431.33,2437.13,2428.5,2436.28);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 07:00:00.000000',2436.28,2442.8,2435.23,2442.59);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 08:00:00.000000',2442.59,2442.76,2440.34,2441.02);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 09:00:00.000000',2441.02,2448.56,2440.92,2447.47);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 10:00:00.000000',2447.47,2449.34,2441.53,2444.64);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 11:00:00.000000',2444.64,2444.97,2439.83,2440.4);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 12:00:00.000000',2440.4,2447.36,2438.88,2446.59);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 13:00:00.000000',2446.59,2456.31,2444.88,2453.28);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 14:00:00.000000',2453.28,2461.38,2447.87,2458.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 15:00:00.000000',2458.6,2467.79,2456.46,2462.1);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 16:00:00.000000',2462.1,2462.27,2452.67,2452.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 17:00:00.000000',2452.71,2454.24,2450.7,2454.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 18:00:00.000000',2454.01,2457.35,2451.73,2455.85);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 19:00:00.000000',2455.85,2458.5,2450.52,2452.93);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 20:00:00.000000',2452.93,2458.09,2451.14,2457.91);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 21:00:00.000000',2457.91,2461.36,2454.9,2461.25);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 22:00:00.000000',2461.25,2466.03,2458.19,2463.4);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-20 23:00:00.000000',2463.4,2466.61,2461.49,2465.56);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 00:00:00.000000',2465.56,2469.51,2457.85,2467.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 01:00:00.000000',2467.71,2467.99,2459.95,2463.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 02:00:00.000000',2463.03,2470.54,2461.77,2466.96);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 03:00:00.000000',2466.96,2482.85,2464.28,2481.14);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 04:00:00.000000',2481.14,2484.3,2472.3,2474.67);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 05:00:00.000000',2474.67,2481.3,2473.46,2479.84);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 06:00:00.000000',2479.84,2484.44,2479.68,2483.75);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 07:00:00.000000',2483.75,2486.21,2466.35,2472.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 08:00:00.000000',2472.76,2479.08,2468.5,2472.22);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 09:00:00.000000',2472.22,2478.56,2467.53,2478.03);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 10:00:00.000000',2478.03,2484.81,2476.57,2481.89);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 11:00:00.000000',2481.89,2482.14,2478.11,2478.35);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 12:00:00.000000',2478.35,2481.2,2475.69,2478.42);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 13:00:00.000000',2478.42,2483.31,2473.89,2475.38);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 14:00:00.000000',2475.38,2479.13,2474.36,2475.7);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 15:00:00.000000',2475.7,2477.23,2464.78,2467.25);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 16:00:00.000000',2467.25,2467.87,2455.15,2455.41);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 17:00:00.000000',2455.41,2459.04,2454.69,2455.61);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 18:00:00.000000',2455.61,2459.47,2454.43,2457.48);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 19:00:00.000000',2457.48,2469.96,2455.91,2462.46);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 20:00:00.000000',2462.46,2466.19,2460.76,2463.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 21:00:00.000000',2463.71,2466.31,2456.02,2459.07);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 22:00:00.000000',2459.07,2463.69,2450.9,2452.78);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-21 23:00:00.000000',2452.78,2462.06,2451.18,2456.66);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 00:00:00.000000',2456.66,2456.95,2452.81,2454.12);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 01:00:00.000000',2454.12,2459.27,2449.39,2458.54);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 02:00:00.000000',2458.54,2469.14,2455.23,2464.45);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 03:00:00.000000',2464.45,2469.74,2463.07,2467.89);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 04:00:00.000000',2467.89,2468.62,2465.92,2466.16);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 05:00:00.000000',2466.16,2471.03,2458.08,2461.09);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 06:00:00.000000',2461.09,2470.18,2457.76,2468.55);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 07:00:00.000000',2468.55,2470.49,2466.13,2467.43);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 08:00:00.000000',2467.43,2468.92,2462.73,2464.11);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 09:00:00.000000',2464.11,2472.81,2463.6,2469.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 10:00:00.000000',2469.76,2477.11,2467.89,2476.91);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 11:00:00.000000',2476.91,2480.03,2466.79,2469.68);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 12:00:00.000000',2469.68,2471.87,2468,2471.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 13:00:00.000000',2471.29,2476.01,2468.36,2473.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 14:00:00.000000',2473.27,2483.53,2471.8,2483.32);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 15:00:00.000000',2483.32,2489.59,2471.71,2475.71);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 16:00:00.000000',2475.71,2478.41,2475.31,2476.67);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 17:00:00.000000',2476.67,2479.2,2469.16,2474.49);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 18:00:00.000000',2474.49,2478.28,2473.93,2474.86);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 19:00:00.000000',2474.86,2475.84,2469.63,2472.76);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 20:00:00.000000',2472.76,2472.99,2470.95,2471.19);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 21:00:00.000000',2471.19,2472.35,2471.13,2472.21);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 22:00:00.000000',2472.21,2475.48,2464.49,2467.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-22 23:00:00.000000',2467.27,2479.91,2466.34,2478.15);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 00:00:00.000000',2478.15,2478.5,2466.31,2469.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 01:00:00.000000',2469.53,2483.93,2465.9,2483.06);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 02:00:00.000000',2483.06,2483.96,2466.04,2468.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 03:00:00.000000',2468.27,2479.5,2466.21,2476.13);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 04:00:00.000000',2476.13,2477.93,2475.23,2476.18);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 05:00:00.000000',2476.18,2482.27,2476.18,2482.23);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 06:00:00.000000',2482.23,2485.08,2477.63,2479.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 07:00:00.000000',2479.24,2484.2,2470.44,2472.38);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 08:00:00.000000',2472.38,2474.43,2467.46,2469.1);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 09:00:00.000000',2469.1,2469.49,2443.87,2446.62);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 10:00:00.000000',2446.62,2446.99,2436.2,2438.93);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 11:00:00.000000',2438.93,2440.63,2428,2428.1);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 12:00:00.000000',2428.1,2432.33,2427.22,2432.26);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 13:00:00.000000',2432.26,2437,2422.5,2424.09);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 14:00:00.000000',2424.09,2430.31,2415.31,2417.42);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 15:00:00.000000',2417.42,2418.24,2412.17,2414.69);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 16:00:00.000000',2414.69,2418.84,2410.51,2415.62);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 17:00:00.000000',2415.62,2418.75,2412.53,2416.49);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 18:00:00.000000',2416.49,2418.65,2408.19,2409.84);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 19:00:00.000000',2409.84,2418.87,2409.49,2413.88);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 20:00:00.000000',2413.88,2419.83,2408.61,2413.22);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 21:00:00.000000',2413.22,2415.59,2409.88,2411.51);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 22:00:00.000000',2411.51,2418.16,2407.46,2410.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-23 23:00:00.000000',2410.05,2411.3,2396.07,2401.58);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 00:00:00.000000',2401.58,2402.98,2390.07,2390.55);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 01:00:00.000000',2390.55,2394.36,2384.07,2384.53);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 02:00:00.000000',2384.53,2388.9,2383.71,2386.29);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 03:00:00.000000',2386.29,2391,2385.76,2389.84);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 04:00:00.000000',2389.84,2393.87,2389.48,2393.75);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 05:00:00.000000',2393.75,2396.89,2392.89,2395.72);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 06:00:00.000000',2395.72,2398.54,2391.51,2392.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 07:00:00.000000',2392.24,2395.56,2389.41,2395.42);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 08:00:00.000000',2395.42,2398.61,2391.6,2397.32);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 09:00:00.000000',2397.32,2398.08,2386.27,2386.97);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 10:00:00.000000',2386.97,2389.56,2381.78,2383.01);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 11:00:00.000000',2383.01,2385.88,2377.29,2384.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 12:00:00.000000',2384.81,2385.58,2381.54,2385.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 13:00:00.000000',2385.24,2386.85,2382.39,2385.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 14:00:00.000000',2385.6,2397.18,2382.1,2394.26);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 15:00:00.000000',2394.26,2400.17,2393.09,2397.44);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 16:00:00.000000',2397.44,2399.41,2392.87,2394.21);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 17:00:00.000000',2394.21,2396.35,2393.84,2394.08);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 18:00:00.000000',2394.08,2394.99,2389.26,2389.77);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 19:00:00.000000',2389.77,2394.28,2372.7,2376.5);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 20:00:00.000000',2376.5,2382.2,2374.94,2378.19);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 21:00:00.000000',2378.19,2379.05,2376.6,2378.05);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 22:00:00.000000',2378.05,2383.56,2354.17,2356.57);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-24 23:00:00.000000',2356.57,2362.92,2352.98,2360.27);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 00:00:00.000000',2360.27,2366.84,2357.44,2366.36);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 01:00:00.000000',2366.36,2373.91,2366.12,2371.48);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 02:00:00.000000',2371.48,2373.28,2357.22,2362.24);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 03:00:00.000000',2362.24,2364.68,2353.17,2356.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 04:00:00.000000',2356.81,2361.04,2356.52,2358.67);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 05:00:00.000000',2358.67,2359.03,2356.38,2357.68);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 06:00:00.000000',2357.68,2358.63,2352.93,2357.36);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 07:00:00.000000',2357.36,2363.82,2354.36,2354.81);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 08:00:00.000000',2354.81,2357.74,2352.29,2356.6);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 09:00:00.000000',2356.6,2367.93,2350.77,2361.86);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 10:00:00.000000',2361.86,2366.73,2358.64,2358.73);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 11:00:00.000000',2358.73,2366.53,2352.8,2364.22);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 12:00:00.000000',2364.22,2364.72,2355.95,2360.55);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 13:00:00.000000',2360.55,2365.93,2359.35,2363.52);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 14:00:00.000000',2363.52,2367.47,2361.53,2362.68);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 15:00:00.000000',2362.68,2368.11,2348.82,2350.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 16:00:00.000000',2350.94,2352.39,2339.29,2341.77);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 17:00:00.000000',2341.77,2346.26,2340.86,2344.74);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 18:00:00.000000',2344.74,2346.17,2342.89,2342.94);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 19:00:00.000000',2342.94,2347.17,2342.55,2343.07);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 20:00:00.000000',2343.07,2354.5,2343.02,2351.54);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 21:00:00.000000',2351.54,2360.08,2347.48,2358.59);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 22:00:00.000000',2358.59,2366.84,2355.23,2363.98);
INSERT INTO "market_candles" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','2026-01-25 23:00:00.000000',2363.98,2364.24,2361.2,2363.75);
CREATE TABLE market_datasets (
	id CHAR(32) NOT NULL, 
	user_id CHAR(32) NOT NULL, 
	symbol VARCHAR(40) NOT NULL, 
	timeframe VARCHAR(5) NOT NULL, 
	data_class VARCHAR(10) NOT NULL, 
	source_label TEXT NOT NULL, 
	original_filename VARCHAR(255), 
	file_sha256 VARCHAR(64), 
	data_sha256 VARCHAR(64) NOT NULL, 
	bar_count INTEGER NOT NULL, 
	first_bar DATETIME NOT NULL, 
	last_bar DATETIME NOT NULL, 
	timezone VARCHAR(40) NOT NULL, 
	validation JSON NOT NULL, 
	created_at DATETIME NOT NULL, verification VARCHAR(20) DEFAULT 'NOT_APPLICABLE' NOT NULL, 
	CONSTRAINT pk_market_datasets PRIMARY KEY (id), 
	CONSTRAINT fk_market_datasets_user_id_users FOREIGN KEY(user_id) REFERENCES users (id), 
	CONSTRAINT uq_market_datasets_user_content UNIQUE (user_id, symbol, timeframe, data_sha256)
);
INSERT INTO "market_datasets" VALUES('fde3bae34bdd41338f7b3ec58a1a13f4','e57d66339d354696a1896be7c73e250b','XAUUSD','H1','DEMO','synthetic generator demo_data.candles v1 (seed = symbol:timeframe)',NULL,NULL,'08a2c2c55271d0680cf35f4d3b7bfd5d6acc53d33cc234820b9889c154c1ef9e',600,'2026-01-01 00:00:00.000000','2026-01-25 23:00:00.000000','UTC','{"bar_count": 600, "declared_step_minutes": 60, "modal_step_minutes": 60, "timeframe_matches": true, "gaps_total": 0, "gaps_weekend": 0, "gaps_other": 0, "largest_gap_minutes": 0, "gap_examples": [], "flat_bars": 0, "warnings": []}','2026-12-22 10:13:03.491483','NOT_APPLICABLE');
CREATE TABLE market_ticks (
	instrument_id CHAR(32) NOT NULL, 
	provider_id VARCHAR(60) NOT NULL, 
	bid NUMERIC(28, 10), 
	ask NUMERIC(28, 10), 
	last_price NUMERIC(28, 10), 
	volume NUMERIC(28, 10), 
	event_timestamp DATETIME NOT NULL, 
	received_timestamp DATETIME NOT NULL, 
	data_quality VARCHAR(20) NOT NULL, 
	source_metadata JSON, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_market_ticks PRIMARY KEY (id), 
	CONSTRAINT fk_market_ticks_instrument_id_instruments FOREIGN KEY(instrument_id) REFERENCES instruments (id)
);
CREATE TABLE notifications (
	user_id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	category VARCHAR(30) NOT NULL, 
	severity VARCHAR(10) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	body TEXT, 
	data JSON, 
	read_at DATETIME, 
	delivered_telegram BOOLEAN NOT NULL, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_notifications PRIMARY KEY (id), 
	CONSTRAINT fk_notifications_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
);
INSERT INTO "notifications" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.382878','POSITION','info','Paper BUY 0.1 XAUUSD @ 2650.3','price source: MANUAL','null',NULL,0,'15136c1f77aa4836815936687954a565');
INSERT INTO "notifications" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.398465','POSITION','info','Paper BUY 0.1 XAUUSD @ 2650.3','price source: MANUAL','null',NULL,0,'0b1cc22c03834727a26b443e728e9abc');
INSERT INTO "notifications" VALUES('e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.445192','POSITION','info','Paper position closed (MANUAL) XAUUSD','P&L 47.0000000000','null',NULL,0,'35b3bac1b75840728f0ce5c7b0f0f461');
CREATE TABLE "orders" (
	account_id CHAR(32) NOT NULL, 
	instrument_id CHAR(32) NOT NULL, 
	side VARCHAR(4) NOT NULL, 
	order_type VARCHAR(20) NOT NULL, 
	volume NUMERIC(28, 10) NOT NULL, 
	requested_price NUMERIC(28, 10), 
	executed_price NUMERIC(28, 10), 
	stop_loss NUMERIC(28, 10), 
	take_profit NUMERIC(28, 10), 
	status VARCHAR(20) NOT NULL, 
	provider_order_id VARCHAR(80), 
	idempotency_key VARCHAR(80) NOT NULL, 
	id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	mode VARCHAR(10) DEFAULT 'PAPER' NOT NULL, 
	symbol VARCHAR(40), 
	request_sha256 VARCHAR(64), 
	reason TEXT, 
	strategy_id CHAR(32), 
	position_id CHAR(32), 
	filled_at DATETIME, 
	CONSTRAINT pk_orders PRIMARY KEY (id), 
	CONSTRAINT uq_orders_idempotency_key UNIQUE (idempotency_key), 
	CONSTRAINT fk_orders_account_id_trading_accounts FOREIGN KEY(account_id) REFERENCES trading_accounts (id), 
	CONSTRAINT fk_orders_instrument_id_instruments FOREIGN KEY(instrument_id) REFERENCES instruments (id), 
	CONSTRAINT fk_orders_position_id_positions FOREIGN KEY(position_id) REFERENCES positions (id), 
	CONSTRAINT fk_orders_strategy_id_strategies FOREIGN KEY(strategy_id) REFERENCES strategies (id)
);
INSERT INTO "orders" VALUES('d50b74afb06e4820b439d818a5ca7bb7','062a4115602f502aaaea63656ee42e48','BUY','MARKET',0.1,NULL,2650.3,2645,2670,'FILLED',NULL,'v100-order-1','b9af1c4130a342ffaf6c1038e7690dc0','2026-12-22 10:13:03.378968','2026-12-22 10:13:03.383709','PAPER','XAUUSD','976cf833aae271c3dbe2c139534a101dc9266f648690d6e082dd17179d0ec74d',NULL,NULL,'77c18cabe4784826933352e437f1c6de','2026-12-22 10:13:03.382001');
INSERT INTO "orders" VALUES('d50b74afb06e4820b439d818a5ca7bb7','062a4115602f502aaaea63656ee42e48','BUY','MARKET',0.1,NULL,2650.3,2645,2670,'FILLED',NULL,'v100-order-2','eec2b1160d6540a480564733510ed1b2','2026-12-22 10:13:03.396677','2026-12-22 10:13:03.398689','PAPER','XAUUSD','976cf833aae271c3dbe2c139534a101dc9266f648690d6e082dd17179d0ec74d',NULL,NULL,'dc5c38fe68e64fa7a7e5a929d0bd340e','2026-12-22 10:13:03.398263');
CREATE TABLE positions (
	account_id CHAR(32) NOT NULL, 
	mode VARCHAR(10) NOT NULL, 
	symbol VARCHAR(40) NOT NULL, 
	side VARCHAR(4) NOT NULL, 
	volume NUMERIC(28, 10) NOT NULL, 
	entry_price NUMERIC(28, 10) NOT NULL, 
	stop_loss NUMERIC(28, 10), 
	take_profit NUMERIC(28, 10), 
	opened_at DATETIME NOT NULL, 
	closed_at DATETIME, 
	close_price NUMERIC(28, 10), 
	realized_pnl NUMERIC(28, 10), 
	commission NUMERIC(28, 10) NOT NULL, 
	status VARCHAR(10) NOT NULL, 
	close_reason VARCHAR(30), 
	strategy_id CHAR(32), 
	note TEXT, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_positions PRIMARY KEY (id), 
	CONSTRAINT fk_positions_account_id_trading_accounts FOREIGN KEY(account_id) REFERENCES trading_accounts (id), 
	CONSTRAINT fk_positions_strategy_id_strategies FOREIGN KEY(strategy_id) REFERENCES strategies (id)
);
INSERT INTO "positions" VALUES('d50b74afb06e4820b439d818a5ca7bb7','PAPER','XAUUSD','BUY',0.1,2650.3,2645,2670,'2026-12-22 10:13:03.381441',NULL,NULL,NULL,0,'OPEN',NULL,NULL,'paper fill on MANUAL quote','77c18cabe4784826933352e437f1c6de');
INSERT INTO "positions" VALUES('d50b74afb06e4820b439d818a5ca7bb7','PAPER','XAUUSD','BUY',0.1,2650.3,2645,2670,'2026-12-22 10:13:03.398007','2026-12-22 10:13:03.444238',2655,47,0,'CLOSED','MANUAL',NULL,'paper fill on MANUAL quote','dc5c38fe68e64fa7a7e5a929d0bd340e');
CREATE TABLE risk_configurations (
	user_id CHAR(32) NOT NULL, 
	account_id CHAR(32), 
	risk_per_trade NUMERIC(28, 10), 
	daily_loss_limit NUMERIC(28, 10), 
	weekly_loss_limit NUMERIC(28, 10), 
	monthly_loss_limit NUMERIC(28, 10), 
	maximum_drawdown NUMERIC(28, 10), 
	aggregate_risk_limit NUMERIC(28, 10), 
	maximum_positions INTEGER, 
	maximum_leverage NUMERIC(28, 10), 
	enabled BOOLEAN NOT NULL, 
	confirmed_by_owner_at DATETIME, 
	id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, consecutive_loss_limit INTEGER, 
	CONSTRAINT pk_risk_configurations PRIMARY KEY (id), 
	CONSTRAINT fk_risk_configurations_account_id_trading_accounts FOREIGN KEY(account_id) REFERENCES trading_accounts (id), 
	CONSTRAINT fk_risk_configurations_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
);
INSERT INTO "risk_configurations" VALUES('e57d66339d354696a1896be7c73e250b',NULL,1,3,6,NULL,15,NULL,3,NULL,1,'2026-12-22 10:13:03.357364','b534fa05c1dd4bdcbefc5dd754f12d84','2026-12-22 10:13:03.348910','2026-12-22 10:13:03.359049',NULL);
CREATE TABLE strategies (
	user_id CHAR(32) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	archived BOOLEAN NOT NULL, 
	id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	CONSTRAINT pk_strategies PRIMARY KEY (id), 
	CONSTRAINT fk_strategies_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
);
INSERT INTO "strategies" VALUES('e57d66339d354696a1896be7c73e250b','EMA Trend Cross','DRAFT',0,'2bdaade585d64148a8e0fe44edbd227e','2026-12-22 10:13:03.455673','2026-12-22 10:13:03.474383');
INSERT INTO "strategies" VALUES('e57d66339d354696a1896be7c73e250b','RSI Mean Reversion','DRAFT',0,'a5b95cd9894746029a504e4d3a59b9ba','2026-12-22 10:13:03.456703','2026-12-22 10:13:03.456708');
INSERT INTO "strategies" VALUES('e57d66339d354696a1896be7c73e250b','Donchian Breakout','DRAFT',0,'75c6e81fc42a4770aa93391f1709e579','2026-12-22 10:13:03.458429','2026-12-22 10:13:03.458433');
CREATE TABLE strategy_versions (
	strategy_id CHAR(32) NOT NULL, 
	version INTEGER NOT NULL, 
	source_type VARCHAR(20) NOT NULL, 
	source_code TEXT, 
	definition JSON NOT NULL, 
	validation_status VARCHAR(20) NOT NULL, 
	execution_mode VARCHAR(20) NOT NULL, 
	created_at DATETIME NOT NULL, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_strategy_versions PRIMARY KEY (id), 
	CONSTRAINT fk_strategy_versions_strategy_id_strategies FOREIGN KEY(strategy_id) REFERENCES strategies (id), 
	CONSTRAINT uq_strategy_versions_strategy_id UNIQUE (strategy_id, version)
);
INSERT INTO "strategy_versions" VALUES('2bdaade585d64148a8e0fe44edbd227e',1,'TEMPLATE',NULL,'{"schema_version": 1, "indicators": {"fast": {"type": "ema", "period": 20, "source": "close"}, "slow": {"type": "ema", "period": 50, "source": "close"}}, "entry_long": {"all": [{"op": "cross_above", "left": "fast", "right": "slow"}], "any": []}, "entry_short": {"all": [{"op": "cross_below", "left": "fast", "right": "slow"}], "any": []}, "exit_long": null, "exit_short": null, "stop_loss": {"type": "atr", "value": 2.0, "period": 14}, "take_profit": {"type": "r_multiple", "value": 2.0}, "trailing_stop": null, "exit_after_bars": null}','VALID','ANALYSIS_ONLY','2026-12-22 10:13:03.457491','7d7bf6d44d41416d9cddfc381a95d1bc');
INSERT INTO "strategy_versions" VALUES('a5b95cd9894746029a504e4d3a59b9ba',1,'TEMPLATE',NULL,'{"schema_version": 1, "indicators": {"rsi": {"type": "rsi", "period": 14, "source": "close"}, "trend": {"type": "sma", "period": 200, "source": "close"}}, "entry_long": {"all": [{"op": "cross_above", "left": "rsi", "right": 30.0}, {"op": "gt", "left": "close", "right": "trend"}], "any": []}, "entry_short": null, "exit_long": {"all": [], "any": [{"op": "gt", "left": "rsi", "right": 65.0}]}, "exit_short": null, "stop_loss": {"type": "atr", "value": 1.5, "period": 14}, "take_profit": {"type": "r_multiple", "value": 1.5}, "trailing_stop": null, "exit_after_bars": null}','VALID','ANALYSIS_ONLY','2026-12-22 10:13:03.458575','208cd88d81fd418d85d533cd15f2a8c2');
INSERT INTO "strategy_versions" VALUES('75c6e81fc42a4770aa93391f1709e579',1,'TEMPLATE',NULL,'{"schema_version": 1, "indicators": {"hi": {"type": "highest", "period": 20, "source": "high"}, "lo": {"type": "lowest", "period": 20, "source": "low"}}, "entry_long": {"all": [{"op": "gt", "left": "close", "right": "hi"}], "any": []}, "entry_short": {"all": [{"op": "lt", "left": "close", "right": "lo"}], "any": []}, "exit_long": null, "exit_short": null, "stop_loss": {"type": "atr", "value": 2.0, "period": 20}, "take_profit": {"type": "r_multiple", "value": 2.5}, "trailing_stop": null, "exit_after_bars": null}','VALID','ANALYSIS_ONLY','2026-12-22 10:13:03.458943','c6c32982351940e2b6c31184909950ee');
INSERT INTO "strategy_versions" VALUES('2bdaade585d64148a8e0fe44edbd227e',2,'VISUAL',NULL,'{"schema_version": 1, "indicators": {"fast": {"type": "ema", "period": 20, "source": "close"}, "slow": {"type": "ema", "period": 50, "source": "close"}}, "entry_long": {"all": [{"op": "cross_above", "left": "fast", "right": "slow"}], "any": []}, "entry_short": {"all": [{"op": "cross_below", "left": "fast", "right": "slow"}], "any": []}, "exit_long": null, "exit_short": null, "stop_loss": {"type": "atr", "value": 2.0, "period": 14}, "take_profit": {"type": "r_multiple", "value": 2.0}, "trailing_stop": null, "exit_after_bars": null}','VALID','ANALYSIS_ONLY','2026-12-22 10:13:03.475704','4fe9ec6165f34f83a50d9f4b9f9219a2');
CREATE TABLE "trading_accounts" (
	user_id CHAR(32) NOT NULL, 
	alias VARCHAR(80) NOT NULL, 
	account_type VARCHAR(30) NOT NULL, 
	broker VARCHAR(120), 
	account_number_masked VARCHAR(40), 
	currency VARCHAR(10) NOT NULL, 
	credential_ref VARCHAR(200), 
	id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	archived BOOLEAN DEFAULT 0 NOT NULL, 
	CONSTRAINT pk_trading_accounts PRIMARY KEY (id), 
	CONSTRAINT fk_trading_accounts_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
);
INSERT INTO "trading_accounts" VALUES('e57d66339d354696a1896be7c73e250b','Paper v1','PAPER',NULL,NULL,'USD',NULL,'d50b74afb06e4820b439d818a5ca7bb7','2026-12-22 10:13:03.263264','2026-12-22 10:13:03.263271',0);
CREATE TABLE "trading_signals" (
	strategy_id CHAR(32) NOT NULL, 
	instrument_id CHAR(32) NOT NULL, 
	direction VARCHAR(5) NOT NULL, 
	entry_price NUMERIC(28, 10), 
	stop_loss NUMERIC(28, 10), 
	take_profit NUMERIC(28, 10), 
	timestamp DATETIME NOT NULL, 
	expiration DATETIME, 
	confidence NUMERIC(28, 10), 
	reasons JSON, 
	validation_status VARCHAR(20) NOT NULL, 
	id CHAR(32) NOT NULL, 
	strategy_version_id CHAR(32), 
	timeframe VARCHAR(5), 
	bar_time DATETIME, 
	data_class VARCHAR(10), 
	CONSTRAINT pk_trading_signals PRIMARY KEY (id), 
	CONSTRAINT fk_trading_signals_instrument_id_instruments FOREIGN KEY(instrument_id) REFERENCES instruments (id), 
	CONSTRAINT fk_trading_signals_strategy_id_strategies FOREIGN KEY(strategy_id) REFERENCES strategies (id), 
	CONSTRAINT fk_trading_signals_strategy_version_id_strategy_versions FOREIGN KEY(strategy_version_id) REFERENCES strategy_versions (id)
);
CREATE TABLE user_sessions (
	user_id CHAR(32) NOT NULL, 
	token_sha256 VARCHAR(64) NOT NULL, 
	created_at DATETIME NOT NULL, 
	expires_at DATETIME NOT NULL, 
	revoked_at DATETIME, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_user_sessions PRIMARY KEY (id), 
	CONSTRAINT fk_user_sessions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id), 
	CONSTRAINT uq_user_sessions_token_sha256 UNIQUE (token_sha256)
);
CREATE TABLE users (
	email VARCHAR(320) NOT NULL, 
	display_name VARCHAR(120) NOT NULL, 
	locale VARCHAR(8) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, password_hash VARCHAR(255), role VARCHAR(20) DEFAULT 'owner' NOT NULL, 
	CONSTRAINT pk_users PRIMARY KEY (id), 
	CONSTRAINT uq_users_email UNIQUE (email)
);
INSERT INTO "users" VALUES('owner@local.gts','Owner','fa',1,'e57d66339d354696a1896be7c73e250b','2026-12-22 10:13:03.205493','2026-12-22 10:13:03.205502',NULL,'owner');
CREATE TABLE walkforward_runs (
	user_id CHAR(32) NOT NULL, 
	created_at DATETIME NOT NULL, 
	strategy_version_id CHAR(32), 
	symbol VARCHAR(40) NOT NULL, 
	timeframe VARCHAR(5) NOT NULL, 
	dataset_id CHAR(32), 
	data_class VARCHAR(10) NOT NULL, 
	engine_version VARCHAR(20) NOT NULL, 
	data_sha256 VARCHAR(64) NOT NULL, 
	config_sha256 VARCHAR(64) NOT NULL, 
	result_sha256 VARCHAR(64) NOT NULL, 
	config JSON NOT NULL, 
	result JSON NOT NULL, 
	id CHAR(32) NOT NULL, 
	CONSTRAINT pk_walkforward_runs PRIMARY KEY (id), 
	CONSTRAINT fk_walkforward_runs_dataset_id_market_datasets FOREIGN KEY(dataset_id) REFERENCES market_datasets (id), 
	CONSTRAINT fk_walkforward_runs_strategy_version_id_strategy_versions FOREIGN KEY(strategy_version_id) REFERENCES strategy_versions (id), 
	CONSTRAINT fk_walkforward_runs_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_ticks_instr_time ON market_ticks (instrument_id, event_timestamp);
CREATE INDEX ix_backtest_runs_user_created ON backtest_runs (user_id, created_at);
CREATE INDEX ix_ai_requests_user_created ON ai_requests (user_id, created_at);
CREATE INDEX ix_notifications_user_created ON notifications (user_id, created_at);
CREATE INDEX ix_positions_account_status ON positions (account_id, status);
CREATE INDEX ix_ledger_account_time ON ledger_entries (account_id, occurred_at);
COMMIT;
