import random
from functools import partial
from selectors import SelectSelector
from api.od import ODAPI
from transformation.cloner import clone_od


def precondition_creature_alive(od: ODAPI, creature: str):
    # Example for a pre-condition
    return od.get_slot_value(od.get(creature), "lives") > 0


def precondition_can_use_door(od: ODAPI, door: str):
    # TODO: Check whether the door can be used by the Hero: Do they have the matching Key?
    for key in od.get_outgoing(od.get_all_instances("Hero")[0], "collectedItem"):
        if od.get_target(od.get_outgoing(od.get(door), "hasA")[0]) == od.get_target(key):
            return True

    return False


def precondition_creature_can_move(od: ODAPI, target_tile: str):
    # TODO: Check whether the target_tile can be occupied by a creature, i.e. it's not an Obstacle
    if od.is_instance(od.get(target_tile),"Obstacle"):
        return False


def precondition_fight_possible(od: ODAPI):
    # TODO: Check whether two creatures are on the same Tile so fighting is possible in the current state
    #QUESTION: do we need to check the number of lives each creature has?
    tile1 = od.get_target(od.get_outgoing(od.get_all_instances("Hero")[0], "locateOn"))
    for _, monster in od.get_all_instances("Monster"):
        tile2 = od.get_target(od.get_outgoing(monster, "locateOn"))
        if tile1 == tile2:
            return True
    return False


def mark_as_moved(od: ODAPI, creature_name: str):
    # TODO: Implement the Helper function to mark the creature as moved
    creature = od.get(creature_name)
    creature_state = od.get_source(od.get_incoming(creature, "creatureStateBelongsTo")[0])
    od.set_slot_value(creature_state, "moved", True)


def action_use_door(od: ODAPI, door: str):
    # TODO: Move the Hero to the connected Door
    door_tile = od.get(door)
    hero_name, hero = od.get_all_instances("Hero")[0]
    connected_door = od.get_target(od.get_outgoing(door_tile,"isConnectedTo")[0])
    next_level = od.get_source(od.get_incoming(connected_door,"hasTile")[0])

    od.delete(od.get_outgoing(hero, "locatedOn")[0])
    od.create_link("new_level_door", "locatedOn", hero, next_level)
    mark_as_moved(od,hero_name)



def action_move_monster(od: ODAPI, monster: str, target_tile: str):
    # TODO: Move the monster to the target_tile
    #Queston: you also mark the mosnter as moved?
    od.delete(od.get_outgoing(od.get(monster), "locatedOn")[0])
    od.create_link("monster_in_target_tile", "locatedOn", od.get(monster), od.get(target_tile))
    mark_as_moved(od,monster)


def action_move_hero(od: ODAPI, target_tile_name: str):
    # TODO: Handle a move of the Hero, incl. all side effects when stepping on special Tiles
    steps=[]
    _, hero = od.get_all_instances("Hero")[0]
    target_tile = od.get(target_tile_name)
    if not precondition_creature_can_move(od,target_tile_name):
        return ("The target tile is an Obstacle")
    #move the hero
    od.delete(od.get_outgoing(hero, "locatedOn")[0])
    od.create_link("next_tile", "locatedOn", hero, target_tile)
    mark_as_moved(od,od.get_name(hero))
    steps.append(f"Hero moved to {target_tile_name}")

    type_tile = od.get_type_name(target_tile)
    item = od.get_source(od.get_incoming(target_tile, "isOn")[0])
    if type_tile == "StandardTile" and len(item)>0:
        od.delete(od.get_incoming(target_tile, "isOn")[0])
        od.create_link("Object collected", "collectedItem", hero, item)
        steps.append(f"The Hero obtained {od.get_type_name(item)}")
    elif type_tile == "StandardTile" and od.get_type_name(item) == "Objective":
        points = od.get_slot_value(item,"points")
        steps.append(f"The Hero gained {points}")
        _,w = od.get_all_instances("WorldState")[0]
        od.set_slot_value(w,"collected_points", od.get_slot_value(w,"collected_points")+ points)
    elif type_tile == "Trap":
        lives = od.get_slot_value(hero,"lives")
        steps.append("The Hero lost one life")
        od.set_slot_value(hero,"lives", lives -1)
    
    return steps


def action_fight(od: ODAPI, hero_name: str, monster_name: str):
    hero = od.get(hero_name)
    monster = od.get(monster_name)

    hero_lives = od.get_slot_value(hero, "lives")
    monster_lives = od.get_slot_value(monster, "lives")

    if hero_lives > monster_lives:
        loser = "monster"
    elif monster_lives > hero_lives:
        loser = "hero"
    elif random.choice([True, False]):
        loser = "hero"
    else:
        loser = "monster"

    if loser == "hero":
        od.set_slot_value(hero, "lives", hero_lives - 1)
        return [f"The hero lost the fight against the monster and now has {hero_lives - 1} lives."]
    else:
        od.set_slot_value(monster, "lives", monster_lives - 1)
        return [f"The monster lost the fight against the hero and now has {monster_lives - 1} lives."]

    hero = od.get(hero_name)
    monster = od.get(monster_name)

    hero_lives = od.get_slot_value(hero, "lives")
    monster_lives = od.get_slot_value(monster, "lives")

    if hero_lives > monster_lives:
        loser = "monster"
    elif monster_lives > hero_lives:
        loser = "hero"
    elif random.choice([True, False]):
        loser = "hero"
    else:
        loser = "monster"

    if loser == "hero":
        od.set_slot_value(hero, "lives", hero_lives - 1)
        return [f"The hero lost the fight against the monster and now has {hero_lives - 1} lives."]
    else:
        od.set_slot_value(monster, "lives", monster_lives - 1)
        return [f"The monster lost the fight against the hero and now has {monster_lives - 1} lives."]



def action_advance_time(od: ODAPI):
    # Example for an action: This advances the time and resets all creatures
    _, clock = od.get_all_instances("Clock")[0]
    time = od.get_slot_value(clock, "time")
    new_time = time + 1
    od.set_slot_value(clock, "time", new_time)
    for _, creature_state in od.get_all_instances("CreatureState"):
        od.set_slot_value(creature_state, "moved", False)

    return [f"Time updated to {new_time}"]


def get_actions(od: ODAPI):
    """
        Retrieve the actions that are possible in the current state
    """
    # Dictionary mapping "Action text" to the (partial) function that is executed
    actions = {}

    # TODO: Determine the currently possible actions and add them to the actions dictionary

    # If no other action is possible, add the (one and only) choice to advance time
    if len(actions) == 0:
        actions["Continue..."] = action_advance_time

    return make_actions_pure(actions.items(), od)


def make_actions_pure(actions, od):
    """
        Adjust the actions so they are executed on a cloned OD
    """
    # Copy model before modifying it
    def exec_pure(action_to_exec, original_od):
        cloned_rt_m = clone_od(original_od.state, original_od.m, original_od.mm)
        new_od = ODAPI(original_od.state, cloned_rt_m, original_od.mm)
        msgs = action_to_exec(new_od)
        return new_od, msgs

    for descr, action in actions:
        yield descr, partial(exec_pure, action, od)


def termination_condition(od: ODAPI):
    _, hero = od.get_all_instances("Hero")[0]
    hero_lives = od.get_slot_value(hero, "lives")
    if hero_lives <= 0:
        return "The Hero has no more lives."

    collected_items = od.get_outgoing(hero, "collectedItem")
    collected_objectives = [item for _, item in collected_items if od.get_type_name(item) == "Objective"]
    all_objectives = od.get_all_instances("Objective")
    if len(collected_objectives) == len(all_objectives):
        return "All Objectives have been collected."
    _, hero = od.get_all_instances("Hero")[0]
    hero_lives = od.get_slot_value(hero, "lives")
    if hero_lives <= 0:
        return "The Hero has no more lives."

    collected_items = od.get_outgoing(hero, "collectedItem")
    collected_objectives = [item for _, item in collected_items if od.get_type_name(item) == "Objective"]
    all_objectives = od.get_all_instances("Objective")
    if len(collected_objectives) == len(all_objectives):
        return "All Objectives have been collected."

    return None