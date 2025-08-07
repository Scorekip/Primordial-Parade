#!/usr/bin/env python3
"""
Test script to demonstrate defense mechanics and element interactions.
"""

import battle
import elements

def test_defense_mechanics():
    """Test the defense mechanics."""
    print("=== Testing Defense Mechanics ===")
    
    # Create a mock character with high defense
    class MockCharacter:
        def __init__(self, name, element, defense):
            self.name = name
            self.element = element
            self.defense = defense
            self.classtype = "Warrior"
            self.effects = []
            self.def_bonus = 0
    
    class MockEnemy:
        def __init__(self, name, element, atk):
            self.name = name
            self.element = element
            self.atk = atk
    
    # Test different defense values
    test_cases = [
        (0, "No defense"),
        (100, "100 defense (1% reduction)"),
        (500, "500 defense (5% reduction)"),
        (8000, "8000 defense (80% reduction - max)"),
        (10000, "10000 defense (80% reduction - capped)")
    ]
    
    attacker = MockEnemy("Test Enemy", "Fire", 1000)
    
    for defense, description in test_cases:
        defender = MockCharacter("Test Character", "Water", defense)
        reduction = battle.calculate_defense_reduction(defender)
        final_dmg, element_mult = battle.calculate_final_damage(attacker, defender, 1000)
        
        print(f"{description}:")
        print(f"  Defense: {defense}")
        print(f"  Damage reduction: {reduction}%")
        print(f"  Final damage: {final_dmg} (from 1000 base)")
        print(f"  Element multiplier: {element_mult:.2f}")
        print()

def test_element_interactions():
    """Test element interactions."""
    print("=== Testing Element Interactions ===")
    
    class MockCharacter:
        def __init__(self, name, element, defense=100):
            self.name = name
            self.element = element
            self.defense = defense
            self.classtype = "Warrior"
            self.effects = []
            self.def_bonus = 0
    
    class MockEnemy:
        def __init__(self, name, element, atk=1000):
            self.name = name
            self.element = element
            self.atk = atk
    
    # Test different element combinations
    test_cases = [
        ("Fire", "Water", "Fire vs Water (weak)"),
        ("Water", "Fire", "Water vs Fire (strong)"),
        ("Nature", "Water", "Nature vs Water (strong)"),
        ("Water", "Nature", "Water vs Nature (weak)"),
        ("Lightning", "Ice", "Lightning vs Ice (strong)"),
        ("Ice", "Lightning", "Ice vs Lightning (weak)"),
        ("Dark", "Light", "Dark vs Light (special)"),
        ("Light", "Dark", "Light vs Dark (special)"),
        ("Fire", "Fire", "Fire vs Fire (neutral)"),
        ("Neutral", "Fire", "Neutral vs Fire (neutral)"),
    ]
    
    for attacker_element, defender_element, description in test_cases:
        attacker = MockEnemy("Attacker", attacker_element, 1000)
        defender = MockCharacter("Defender", defender_element, 100)
        
        final_dmg, element_mult = battle.calculate_final_damage(attacker, defender, 1000)
        
        print(f"{description}:")
        print(f"  Element multiplier: {element_mult:.2f}")
        print(f"  Final damage: {final_dmg}")
        print()

if __name__ == "__main__":
    test_defense_mechanics()
    test_element_interactions()
    print("All tests completed!") 