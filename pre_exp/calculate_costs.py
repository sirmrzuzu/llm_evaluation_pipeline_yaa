class Model:
    def __init__(self, input: int, output: int, reasoning_config: dict):
        self.input = input
        self.output = output
        self.reasoning_config = reasoning_config

def get_cost_for_single_request(input_token, output_token, Model):
    cost = 0
    cost += input_token * (Model.input/1000000)
    cost += output_token * (Model.output/1000000)
    return cost

def get_cost_for_exp(cells: int, requests: int, reasoning: str, model: Model):
    nmb_input_token = model.reasoning_config[reasoning][0]
    nmb_output_token = model.reasoning_config[reasoning][1]
    return requests * cells * get_cost_for_single_request(nmb_input_token, nmb_output_token, model)

astra6 = Model(5, 25, {"default": (350,3200), "max": (350,20500)})

opus55 = Model(2, 10, {"max": (600,72000)})
print(get_cost_for_single_request(350, 15500, astra6))
print(get_cost_for_single_request(600, 72000, opus55))

# Set Configuration
requests = 25
total_cells = 3 + 12 + 3
total_requests = total_cells * requests
cost_exp1 = get_cost_for_exp(3, requests, "max", astra6)
cost_exp2 = get_cost_for_exp(12, requests, "max", astra6)
cost_exp3 = get_cost_for_exp(3, requests, "max", astra6)
total_cost = cost_exp1 + cost_exp2 + cost_exp3
print(f"Set Configuration ASTRA6: {requests} requests")
print("cost_exp1: ", cost_exp1)
print("cost_exp2: ", cost_exp2)
print("cost_exp3: ", cost_exp3)
print("total_cost: ", total_cost)
print("total_requests: ", total_requests)

# Reduced Configuration
requests = 30
total_cells = 3 + 12 + 3
total_requests = total_cells * requests
cost_exp1 = get_cost_for_exp(3, requests, "max", astra6)
cost_exp2 = get_cost_for_exp(12, requests, "max", astra6)
cost_exp3 = get_cost_for_exp(3, requests, "max", astra6)
total_cost = cost_exp1 + cost_exp2 + cost_exp3
print(f"Reduced Configuration: {requests} requests")
print("cost_exp1: ", cost_exp1)
print("cost_exp2: ", cost_exp2)
print("cost_exp3: ", cost_exp3)
print("total_cost: ", total_cost)
print("total_requests: ", total_requests)

# Reduced Configuration
requests = 25
total_cells = 3 + 12 + 3
total_requests = total_cells * requests
cost_exp1 = get_cost_for_exp(3, requests, "max", opus55)
cost_exp2 = get_cost_for_exp(12, requests, "max", opus55)
cost_exp3 = get_cost_for_exp(3, requests, "max", opus55)
total_cost = cost_exp1 + cost_exp2 + cost_exp3
print(f"Opus Config: {requests} requests")
print("cost_exp1: ", cost_exp1)
print("cost_exp2: ", cost_exp2)
print("cost_exp3: ", cost_exp3)
print("total_cost: ", total_cost)
print("total_requests: ", total_requests)
