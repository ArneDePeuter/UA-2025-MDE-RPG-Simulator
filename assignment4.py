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
    
    if od.get_type_name(od.get(target_tile)) == "Obstacle":
        print("x")
        return False
    return True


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

def action_move_monster_random(od: ODAPI, monster_name: str):

    monster= od.get(monster_name)
    tile = od.get_target(od.get_outgoing(monster, "locatedOn")[0])

    adjacent_tiles = []
    for t in od.get_outgoing(tile, "adjacentTo"):
        next_tile = od.get_target(t)
        if precondition_creature_can_move(od, od.get_name(next_tile)):
            adjacent_tiles.append((t, next_tile))

    if not adjacent_tiles:
        mark_as_moved(od, od.get_name(monster))
        return [f"{od.get_name(monster)} can't move."]

    link, available_tile = random.choice(adjacent_tiles)
    direction = od.get_slot_value(link, "direction")
    

    action_move_monster(od, od.get_name(monster), od.get_name(available_tile))
    mark_as_moved(od, od.get_name(monster))

    return [f"{od.get_name(monster)} moved to tile {od.get_name(available_tile)}"]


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
    item_exists = len(od.get_incoming(target_tile, "isOn")) > 0
    if type_tile == "StandardTile" and item_exists:
        item = od.get_source(od.get_incoming(target_tile, "isOn")[0])
        if od.get_type_name(item) == "Objective":
            points = od.get_slot_value(item,"points")
            steps.append(f"The Hero gained {points}")
            _,w = od.get_all_instances("WorldState")[0]
            od.set_slot_value(w,"collected_points", od.get_slot_value(w,"collected_points")+ points)
            od.delete(od.get_incoming(target_tile, "isOn")[0])
        else:
            od.delete(od.get_incoming(target_tile, "isOn")[0])
            od.create_link("Object collected", "collectedItem", hero, item)
            steps.append(f"The Hero obtained {od.get_type_name(item)}")
        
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
    #Hero
    _, hero = od.get_all_instances("Hero")[0]
    tile = od.get_target(od.get_outgoing(hero, "locatedOn")[0])
    state = od.get_source(od.get_incoming(hero, "creatureStateBelongsTo")[0])

    print(od.get_slot_value(state, "moved"))

    if not od.get_slot_value(state, "moved"):
        adjacent_tiles = od.get_outgoing(tile, "adjacentTo")
        for t in adjacent_tiles:
            next_tile = od.get_name(od.get_target(t))
            print(next_tile)
            if precondition_creature_can_move(od,next_tile):
                actions[f"The hero moves to tile {next_tile}, situated on the {od.get_slot_value(t,"direction")}"] = partial(
                    action_move_hero, target_tile_name = next_tile
                )

        if od.get_type_name(tile) == "Door" and precondition_can_use_door(od,od.get_name(tile)):
            actions[f"The hero opens the door {od.get_name(tile)}"] = partial(
                action_use_door, door = od.get_name(tile)
            )

        if len(actions) > 0:
            return make_actions_pure(actions.items(), od)

    # TODO: Determine the currently possible actions and add them to the actions dictionary
    #Monster
    level = od.get_source(od.get_incoming(tile,"hasTile")[0])
    for _, monster in od.get_all_instances("Monster"):
        if od.get_slot_value(monster, "lives") > 0:
            monster_state = od.get_source(od.get_incoming(monster, "creatureStateBelongsTo")[0])
            if od.get_slot_value(monster_state, "moved"):
                continue
            m_tile = od.get_target(od.get_outgoing(monster, "locatedOn")[0])
            if od.get_source(od.get_incoming(m_tile, "hasTile")[0]) == level:
                actions["Listening for monsters"] = partial(
                    action_move_monster_random,
                    monster_name=od.get_name(monster)
                )
                return make_actions_pure(actions.items(), od)
          
    if precondition_fight_possible(od):
        find_monster = None
        _, hero = od.get_all_instances("Hero")[0]
        tile = od.get_target(od.get_outgoing(hero, "locatedOn")[0])
        
        for _, monster in od.get_all_instances("Monster"):
            m_tile = od.get_target(od.get_outgoing(monster, "locateOn")[0])
            if m_tile == tile:
                find_monster = monster
                break

        if find_monster is not None:
            actions["Hero and monster are fighting"] = partial(
                action_fight,
                hero_name=od.get_name(hero),
                monster_name=od.get_name(find_monster)
            )
            return make_actions_pure(actions.items(), od)

    # If no other action is possible, add the (one and only) choice to advance time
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