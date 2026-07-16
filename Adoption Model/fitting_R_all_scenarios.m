% MATLAB Growth Rate Fitting Script - Parallel Processing for All Scenarios
% Fits R_i for each tract across all scenarios (S20, S40, S60, S80, S100) in parallel
%
% Run: fitting_R_all_scenarios
%
% This script processes all scenarios simultaneously using parallel computing.
% Requires Parallel Computing Toolbox for best performance, but will fall back
% to sequential processing if unavailable.

function fitting_R_all_scenarios()
    % Scenarios to process
    scenarios = [20, 40, 60, 80, 100];
    
    % Check for Parallel Computing Toolbox
    has_parallel_toolbox = license('test', 'distrib_computing_toolbox');
    
    if has_parallel_toolbox
        % Try to start parallel pool if not already running
        poolobj = gcp('nocreate');
        if isempty(poolobj)
            try
                poolobj = parpool('local');
                fprintf('Started parallel pool with %d workers\n', poolobj.NumWorkers);
            catch
                fprintf('Warning: Could not start parallel pool. Processing sequentially.\n');
                has_parallel_toolbox = false;
            end
        else
            fprintf('Using existing parallel pool with %d workers\n', poolobj.NumWorkers);
        end
    end
    
    % Paths
    project_root = fileparts(mfilename('fullpath'));
    logs_dir = fullfile(project_root, 'intermediate', 'logs');
    if ~exist(logs_dir, 'dir'), mkdir(logs_dir); end
    
    fprintf('%s\n', repmat('=', 1, 80));
    fprintf('Processing %d scenarios: ', length(scenarios));
    fprintf('S%d ', scenarios);
    fprintf('\n');
    fprintf('%s\n', repmat('=', 1, 80));
    fprintf('\n');
    
    % Track results and errors
    results_summary = cell(length(scenarios), 1);
    errors_occurred = false;
    
    tic;
    
    if has_parallel_toolbox
        % Parallel processing
        fprintf('Processing scenarios in parallel...\n');
        parfor i = 1:length(scenarios)
            scenario = scenarios(i);
            try
                fprintf('[Worker] Starting scenario S%d...\n', scenario);
                result = process_scenario(scenario);
                results_summary{i} = result;
                fprintf('[Worker] Completed scenario S%d: %d tracts fitted\n', scenario, result.n_tracts);
            catch ME
                fprintf('[Worker] ERROR in scenario S%d: %s\n', scenario, ME.message);
                results_summary{i} = struct('scenario', scenario, 'success', false, 'error', ME.message);
                errors_occurred = true;
            end
        end
    else
        % Sequential processing
        fprintf('Processing scenarios sequentially (no parallel toolbox)...\n');
        for i = 1:length(scenarios)
            scenario = scenarios(i);
            try
                fprintf('Starting scenario S%d (%d/%d)...\n', scenario, i, length(scenarios));
                result = process_scenario(scenario);
                results_summary{i} = result;
                fprintf('Completed scenario S%d: %d tracts fitted\n', scenario, result.n_tracts);
            catch ME
                fprintf('ERROR in scenario S%d: %s\n', scenario, ME.message);
                results_summary{i} = struct('scenario', scenario, 'success', false, 'error', ME.message);
                errors_occurred = true;
            end
        end
    end
    
    elapsed_time = toc;
    
    % Print summary
    fprintf('\n');
    fprintf('%s\n', repmat('=', 1, 80));
    fprintf('SUMMARY\n');
    fprintf('%s\n', repmat('=', 1, 80));
    fprintf('\n');
    fprintf('Total time: %.2f seconds (%.2f minutes)\n', elapsed_time, elapsed_time/60);
    fprintf('\n');
    
    for i = 1:length(scenarios)
        scenario = scenarios(i);
        if ~isempty(results_summary{i}) && isfield(results_summary{i}, 'success') && results_summary{i}.success
            fprintf('Scenario S%d: SUCCESS - %d tracts fitted\n', scenario, results_summary{i}.n_tracts);
        elseif ~isempty(results_summary{i}) && isfield(results_summary{i}, 'error')
            fprintf('Scenario S%d: FAILED - %s\n', scenario, results_summary{i}.error);
        else
            fprintf('Scenario S%d: Status unknown\n', scenario);
        end
    end
    
    if errors_occurred
        fprintf('\nWARNING: Some scenarios encountered errors. Check logs for details.\n');
    else
        fprintf('\nAll scenarios completed successfully!\n');
    end
    
    fprintf('%s\n', repmat('=', 1, 80));
    fprintf('\n');
end

function result = process_scenario(scenario)
    % Process a single scenario (extracted from fitting_R.m logic)
    % Fixed parameters
    T_HALF = 2037.5;
    R_MIN_EXPECTED = 0.05;
    R_MAX_EXPECTED = 0.5;
    
    % Paths
    project_root = fileparts(mfilename('fullpath'));
    matlab_inputs_dir = fullfile(project_root, 'intermediate', 'matlab_inputs');
    outputs_dir = fullfile(project_root, 'outputs');
    logs_dir = fullfile(project_root, 'intermediate', 'logs');
    
    % Ensure directories exist
    if ~exist(logs_dir, 'dir'), mkdir(logs_dir); end
    if ~exist(outputs_dir, 'dir'), mkdir(outputs_dir); end
    
    % File paths
    fitting_file = fullfile(matlab_inputs_dir, sprintf('fitting_dataset_S%d.csv', scenario));
    params_file = fullfile(matlab_inputs_dir, sprintf('tract_params_S%d.csv', scenario));
    output_file = fullfile(outputs_dir, sprintf('tract_growth_rates_S%d.csv', scenario));
    summary_file = fullfile(outputs_dir, sprintf('matlab_fit_summary_S%d.txt', scenario));
    failures_file = fullfile(logs_dir, sprintf('fit_failures_S%d.csv', scenario));
    
    % Check inputs exist
    if ~exist(fitting_file, 'file')
        error('Missing fitting dataset: %s', fitting_file);
    end
    if ~exist(params_file, 'file')
        error('Missing tract params: %s', params_file);
    end
    
    % Load data
    fitting_data = readtable(fitting_file);
    tract_params = readtable(params_file);
    
    % Validate columns
    required_fitting = {'tract_id', 'year', 'y_obs', 'V_i_weight', 'is_target_point', 'K_i'};
    required_params = {'tract_id', 'K_i', 'R_guess', 'R_min', 'R_max', 'PF_new'};
    
    for col = required_fitting
        if ~ismember(col{1}, fitting_data.Properties.VariableNames)
            error('Missing column in fitting dataset: %s', col{1});
        end
    end
    for col = required_params
        if ~ismember(col{1}, tract_params.Properties.VariableNames)
            error('Missing column in tract params: %s', col{1});
        end
    end
    
    % Convert tract_id to string for consistency
    if isnumeric(fitting_data.tract_id)
        fitting_data.tract_id = cellstr(num2str(fitting_data.tract_id));
    else
        fitting_data.tract_id = cellstr(string(fitting_data.tract_id));
    end
    if isnumeric(tract_params.tract_id)
        tract_params.tract_id = cellstr(num2str(tract_params.tract_id));
    else
        tract_params.tract_id = cellstr(string(tract_params.tract_id));
    end
    
    % Get unique tracts
    unique_tracts = unique(tract_params.tract_id);
    n_tracts = length(unique_tracts);
    
    % Initialize results
    results = cell(n_tracts, 1);
    failures = [];
    
    % Check for Optimization Toolbox
    has_optim_toolbox = license('test', 'optimization_toolbox');
    
    % Process each tract
    for i = 1:n_tracts
        tract_id = unique_tracts{i};
        
        % Get tract parameters
        tract_idx = strcmp(tract_params.tract_id, tract_id);
        if sum(tract_idx) ~= 1
            failures = [failures; {tract_id, 'duplicate_or_missing_params'}];
            continue;
        end
        
        K_i = tract_params.K_i(tract_idx);
        R_guess = tract_params.R_guess(tract_idx);
        R_min = tract_params.R_min(tract_idx);
        R_max = tract_params.R_max(tract_idx);
        
        % Validate bounds
        if abs(R_min - R_MIN_EXPECTED) > 1e-6 || abs(R_max - R_MAX_EXPECTED) > 1e-6
            failures = [failures; {tract_id, sprintf('invalid_bounds_Rmin=%.3f_Rmax=%.3f', R_min, R_max)}];
            continue;
        end
        
        % Get fitting data for this tract
        tract_data_idx = strcmp(fitting_data.tract_id, tract_id);
        tract_data = fitting_data(tract_data_idx, :);
        
        if height(tract_data) < 2
            failures = [failures; {tract_id, 'insufficient_data'}];
            % Use R_guess as fallback
            result_row = create_result_row(tract_params, tract_idx, tract_id, R_guess, ...
                height(tract_data), 0, false, NaN, NaN, 'insufficient_data');
            results{i} = result_row;
            continue;
        end
        
        % Extract observations
        years = tract_data.year;
        y_obs = tract_data.y_obs;
        weights = tract_data.V_i_weight;
        is_target = tract_data.is_target_point;
        
        % Clamp y_obs to [0,1]
        y_obs_clamped = max(0, min(1, y_obs));
        y_obs = y_obs_clamped;
        
        % Count points
        n_historic = sum(is_target == 0);
        has_target_pt = any(is_target == 1);
        n_total = height(tract_data);
        
        % Fit R_i
        try
            if has_optim_toolbox
                % Use lsqcurvefit
                fun = @(R, t) logistic_model(t, R, K_i, T_HALF);
                x0 = R_guess;
                lb = R_min;
                ub = R_max;
                options = optimoptions('lsqcurvefit', 'Display', 'off');
                [R_fit, ~, ~, exitflag] = lsqcurvefit(fun, x0, years, y_obs, lb, ub, options, ...
                    'Weights', sqrt(weights));
                
                if exitflag <= 0
                    % Try multi-start
                    R_fit = try_multistart(years, y_obs, weights, R_guess, R_min, R_max, K_i, T_HALF);
                    fit_status = 'solver_fail_recovered';
                else
                    fit_status = 'success';
                end
            else
                % Use fminbnd
                R_fit = try_fminbnd(years, y_obs, weights, R_guess, R_min, R_max, K_i, T_HALF);
                fit_status = 'success';
            end
            
            % Compute residuals
            y_pred = logistic_model(years, R_fit, K_i, T_HALF);
            residuals = sqrt(weights) .* (y_obs - y_pred);
            sse = sum(residuals.^2);
            rmse = sqrt(mean(residuals.^2));
            
        catch ME
            % Fallback to multi-start
            try
                R_fit = try_multistart(years, y_obs, weights, R_guess, R_min, R_max, K_i, T_HALF);
                y_pred = logistic_model(years, R_fit, K_i, T_HALF);
                residuals = sqrt(weights) .* (y_obs - y_pred);
                sse = sum(residuals.^2);
                rmse = sqrt(mean(residuals.^2));
                fit_status = 'solver_fail_recovered';
            catch
                R_fit = R_guess;
                y_pred = logistic_model(years, R_fit, K_i, T_HALF);
                residuals = sqrt(weights) .* (y_obs - y_pred);
                sse = sum(residuals.^2);
                rmse = sqrt(mean(residuals.^2));
                fit_status = 'solver_fail';
                failures = [failures; {tract_id, sprintf('solver_error_%s', ME.message)}];
            end
        end
        
        % Create result row
        result_row = create_result_row(tract_params, tract_idx, tract_id, R_fit, ...
            n_total, n_historic, has_target_pt, rmse, sse, fit_status);
        results{i} = result_row;
        
        if mod(i, 1000) == 0
            fprintf('[S%d] Processed %d/%d tracts...\n', scenario, i, n_tracts);
        end
    end
    
    % Combine results
    results_table = vertcat(results{:});
    
    % Write output
    writetable(results_table, output_file);
    
    % Write summary
    write_summary(results_table, summary_file, scenario);
    
    % Write failures if any
    if ~isempty(failures)
        failures_table = cell2table(failures, 'VariableNames', {'tract_id', 'reason'});
        writetable(failures_table, failures_file);
    end
    
    % Return summary
    result = struct();
    result.scenario = scenario;
    result.success = true;
    result.n_tracts = n_tracts;
    result.n_failures = length(failures);
end

function y = logistic_model(t, R, K, t_half)
    % Logistic adoption fraction model: A(t) = K / (1 + exp(-R*(t - t_half)))
    y = K ./ (1 + exp(-R .* (t - t_half)));
end

function R_fit = try_multistart(years, y_obs, weights, R_guess, R_min, R_max, K_i, T_HALF)
    % Multi-start optimization
    candidates = [0.5, 1.0, 1.5, 2.0] * R_guess;
    candidates = max(R_min, min(R_max, candidates));
    candidates = unique(candidates);
    
    best_sse = Inf;
    best_R = R_guess;
    
    for R_cand = candidates
        y_pred = logistic_model(years, R_cand, K_i, T_HALF);
        residuals = sqrt(weights) .* (y_obs - y_pred);
        sse = sum(residuals.^2);
        if sse < best_sse
            best_sse = sse;
            best_R = R_cand;
        end
    end
    
    R_fit = best_R;
end

function R_fit = try_fminbnd(years, y_obs, weights, R_guess, R_min, R_max, K_i, T_HALF)
    % Minimize SSE using fminbnd
    objfun = @(R) sum((sqrt(weights) .* (y_obs - logistic_model(years, R, K_i, T_HALF))).^2);
    R_fit = fminbnd(objfun, R_min, R_max);
end

function result = create_result_row(tract_params, tract_idx, tract_id, R_fit, ...
    n_total, n_historic, has_target_pt, rmse, sse, fit_status)
    % Create result row with all required columns
    result = table();
    result.tract_id = {tract_id};
    result.county_id = tract_params.county_id(tract_idx);
    result.state_id = tract_params.state_id(tract_idx);
    result.state_name = tract_params.state_name(tract_idx);
    result.K_i = tract_params.K_i(tract_idx);
    result.V_i = tract_params.V_i(tract_idx);
    result.R_fit = R_fit;
    result.R_guess = tract_params.R_guess(tract_idx);
    result.R_min = tract_params.R_min(tract_idx);
    result.R_max = tract_params.R_max(tract_idx);
    result.PF_new = tract_params.PF_new(tract_idx);
    
    % Component indices
    if ismember('r_state', tract_params.Properties.VariableNames)
        result.r_state = tract_params.r_state(tract_idx);
    else
        result.r_state = NaN;
    end
    if ismember('r_inc', tract_params.Properties.VariableNames)
        result.r_inc = tract_params.r_inc(tract_idx);
    else
        result.r_inc = NaN;
    end
    if ismember('r_edu', tract_params.Properties.VariableNames)
        result.r_edu = tract_params.r_edu(tract_idx);
    else
        result.r_edu = NaN;
    end
    if ismember('r_neigh', tract_params.Properties.VariableNames)
        result.r_neigh = tract_params.r_neigh(tract_idx);
    else
        result.r_neigh = NaN;
    end
    
    % Imputation flags
    if ismember('r_state_imputed', tract_params.Properties.VariableNames)
        result.r_state_imputed = tract_params.r_state_imputed(tract_idx);
    else
        result.r_state_imputed = false;
    end
    if ismember('r_inc_imputed', tract_params.Properties.VariableNames)
        result.r_inc_imputed = tract_params.r_inc_imputed(tract_idx);
    else
        result.r_inc_imputed = false;
    end
    if ismember('r_edu_imputed', tract_params.Properties.VariableNames)
        result.r_edu_imputed = tract_params.r_edu_imputed(tract_idx);
    else
        result.r_edu_imputed = false;
    end
    if ismember('r_neigh_imputed', tract_params.Properties.VariableNames)
        result.r_neigh_imputed = tract_params.r_neigh_imputed(tract_idx);
    else
        result.r_neigh_imputed = false;
    end
    if ismember('PF_imputed', tract_params.Properties.VariableNames)
        result.PF_imputed = tract_params.PF_imputed(tract_idx);
    else
        result.PF_imputed = false;
    end
    
    % Fit diagnostics
    result.n_points_total = n_total;
    result.n_historic_points = n_historic;
    result.has_target_point = has_target_pt;
    result.rmse = rmse;
    result.sse = sse;
    result.fit_status = {fit_status};
end

function write_summary(results_table, summary_file, scenario)
    % Write summary statistics
    fid = fopen(summary_file, 'w');
    fprintf(fid, 'MATLAB Growth Rate Fitting Summary - Scenario S%d\n', scenario);
    fprintf(fid, '%s\n', repmat('=', 1, 80));
    fprintf(fid, '\n\n');
    fprintf(fid, 'Total tracts: %d\n', height(results_table));
    fprintf(fid, 'Successful fits: %d\n', sum(strcmp(results_table.fit_status, 'success')));
    recovered = sum(contains(results_table.fit_status, 'recovered'));
    unrecovered = sum(contains(results_table.fit_status, 'fail') & ~contains(results_table.fit_status, 'recovered'));
    fprintf(fid, 'Solver failures (recovered): %d\n', recovered);
    fprintf(fid, 'Solver failures (unrecovered): %d\n', unrecovered);
    fprintf(fid, 'Insufficient data: %d\n', sum(strcmp(results_table.fit_status, 'insufficient_data')));
    fprintf(fid, '\n');
    fprintf(fid, 'R_fit statistics:\n');
    fprintf(fid, '  Min: %.6f\n', min(results_table.R_fit));
    fprintf(fid, '  Max: %.6f\n', max(results_table.R_fit));
    fprintf(fid, '  Mean: %.6f\n', mean(results_table.R_fit));
    fprintf(fid, '  Median: %.6f\n', median(results_table.R_fit));
    fprintf(fid, '  Std: %.6f\n', std(results_table.R_fit));
    fprintf(fid, '\n');
    fprintf(fid, 'RMSE statistics:\n');
    valid_rmse = results_table.rmse(~isnan(results_table.rmse));
    if ~isempty(valid_rmse)
        fprintf(fid, '  Min: %.6f\n', min(valid_rmse));
        fprintf(fid, '  Max: %.6f\n', max(valid_rmse));
        fprintf(fid, '  Mean: %.6f\n', mean(valid_rmse));
        fprintf(fid, '  Median: %.6f\n', median(valid_rmse));
    end
    fclose(fid);
end

