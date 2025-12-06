from flask import Flask, request, jsonify
from flask_cors import CORS
import random
import copy

app = Flask(__name__)
CORS(app)

class Item:
    def __init__(self, id, name, weight, value):
        self.id = id
        self.name = name
        self.weight = weight
        self.value = value
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'weight': self.weight,
            'value': self.value
        }

class Solution:
    def __init__(self, items, selected_indices=None):
        self.items = items
        self.selected_indices = selected_indices if selected_indices else []
        self.total_weight = 0
        self.total_value = 0
        self.calculate_fitness()   
    def calculate_fitness(self):
        self.total_weight = 0
        self.total_value = 0
        for idx in self.selected_indices:
            self.total_weight += self.items[idx].weight
            self.total_value += self.items[idx].value 
    def is_valid(self, capacity):
        return self.total_weight <= capacity
    def clone(self):
        return Solution(self.items, copy.deepcopy(self.selected_indices))
    def to_dict(self):
        return {
            'selected_indices': self.selected_indices,
            'selected_items': [self.items[idx].to_dict() for idx in self.selected_indices],
            'total_weight': self.total_weight,
            'total_value': self.total_value
        }

class HillClimbingSolver:
    def __init__(self, items, capacity, max_iterations=1000):
        self.items = items
        self.capacity = capacity
        self.max_iterations = max_iterations
        self.history = [] 
    def solve(self):
        current_solution = self.generate_random_solution()
        self.history.append({
            'iteration': 0,
            'value': current_solution.total_value,
            'weight': current_solution.total_weight
        })   
        for i in range(self.max_iterations):
            neighbors = self.generate_neighbors(current_solution)
            
            if not neighbors:
                break

            best_neighbor = max(neighbors, key=lambda x: x.total_value)

            if best_neighbor.total_value <= current_solution.total_value:
                break
            
            current_solution = best_neighbor
            self.history.append({
                'iteration': i + 1,
                'value': current_solution.total_value,
                'weight': current_solution.total_weight
            })
        
        return current_solution
    
    def generate_random_solution(self):
        selected = []
        indices = list(range(len(self.items)))
        random.shuffle(indices)
        
        total_weight = 0
        for idx in indices:
            if total_weight + self.items[idx].weight <= self.capacity:
                selected.append(idx)
                total_weight += self.items[idx].weight
        
        return Solution(self.items, selected)
    
    def generate_neighbors(self, solution):
        neighbors = []

        for i in range(len(self.items)):
            if i not in solution.selected_indices:
                new_solution = solution.clone()
                new_solution.selected_indices.append(i)
                new_solution.calculate_fitness()
                if new_solution.is_valid(self.capacity):
                    neighbors.append(new_solution)

        for idx in solution.selected_indices:
            new_solution = solution.clone()
            new_solution.selected_indices.remove(idx)
            new_solution.calculate_fitness()
            neighbors.append(new_solution)

        for selected_idx in solution.selected_indices:
            for i in range(len(self.items)):
                if i not in solution.selected_indices:
                    new_solution = solution.clone()
                    new_solution.selected_indices.remove(selected_idx)
                    new_solution.selected_indices.append(i)
                    new_solution.calculate_fitness()
                    if new_solution.is_valid(self.capacity):
                        neighbors.append(new_solution)
        
        return neighbors

class ACOSolver:
    def __init__(self, items, capacity, num_ants=20, num_iterations=100, 
                 alpha=1.0, beta=2.0, evaporation=0.5, Q=100):
        self.items = items
        self.capacity = capacity
        self.num_ants = num_ants
        self.num_iterations = num_iterations
        self.alpha = alpha  
        self.beta = beta    
        self.evaporation = evaporation 
        self.Q = Q  
        self.pheromone = [1.0] * len(items)  
        self.history = []

    def solve(self):
        best_solution = None
        
        for iteration in range(self.num_iterations):
            solutions = []

            for ant in range(self.num_ants):
                solution = self.construct_solution()
                solutions.append(solution)

                if best_solution is None or solution.total_value > best_solution.total_value:
                    best_solution = solution.clone()

            self.update_pheromone(solutions)
            
            self.history.append({
                'iteration': iteration,
                'value': best_solution.total_value,
                'weight': best_solution.total_weight
            })
        
        return best_solution
    
    def construct_solution(self):
        selected = []
        total_weight = 0
        available = set(range(len(self.items)))
        
        while available:
            probabilities = self.calculate_probabilities(available, total_weight)
            
            if not probabilities:
                break

            selected_idx = self.select_item(probabilities)
            
            if total_weight + self.items[selected_idx].weight <= self.capacity:
                selected.append(selected_idx)
                total_weight += self.items[selected_idx].weight
            
            available.remove(selected_idx)
        
        return Solution(self.items, selected)
    
    def calculate_probabilities(self, available, current_weight):
        probabilities = []
        total_prob = 0
        
        for idx in available:
            if current_weight + self.items[idx].weight <= self.capacity:
                heuristic = self.items[idx].value / self.items[idx].weight
                prob = (self.pheromone[idx] ** self.alpha) * (heuristic ** self.beta)
                probabilities.append({'idx': idx, 'prob': prob})
                total_prob += prob

        if total_prob > 0:
            for p in probabilities:
                p['prob'] /= total_prob
        
        return probabilities
    
    def select_item(self, probabilities):
        rand = random.random()
        cumulative = 0
        
        for p in probabilities:
            cumulative += p['prob']
            if rand <= cumulative:
                return p['idx']
        
        return probabilities[-1]['idx']
    
    def update_pheromone(self, solutions):
        for i in range(len(self.pheromone)):
            self.pheromone[i] *= (1 - self.evaporation)

        for solution in solutions:
            deposit = self.Q / (solution.total_weight if solution.total_weight > 0 else 1)
            for idx in solution.selected_indices:
                self.pheromone[idx] += deposit

@app.route('/api/solve', methods=['POST'])
def solve_knapsack():
    try:
        data = request.json
        items_data = data['items']
        capacity = data['capacity']

        items = []
        for item_data in items_data:
            item = Item(
                item_data['id'],
                item_data['name'],
                item_data['weight'],
                item_data['value']
            )
            items.append(item)

        hc_solver = HillClimbingSolver(items, capacity, max_iterations=500)
        hc_solution = hc_solver.solve()

        aco_solver = ACOSolver(items, capacity, num_ants=20, num_iterations=50)
        aco_solution = aco_solver.solve()

        result = {
            'hillClimbing': {
                'solution': hc_solution.to_dict(),
                'history': hc_solver.history
            },
            'aco': {
                'solution': aco_solution.to_dict(),
                'history': aco_solver.history
            }
        }
        
        return jsonify(result)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/')
def index():
    return '''
    <h1>Knapsack Problem Solver API</h1>
    <p>API đang chạy thành công!</p>
    <p>Sử dụng POST /api/solve để giải bài toán</p>
    '''

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)