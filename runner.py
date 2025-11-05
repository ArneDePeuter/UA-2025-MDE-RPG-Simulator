from muMLE.api.od import ODAPI
from muMLE.bootstrap.scd import bootstrap_scd
from muMLE.state.devstate import DevState
from muMLE.util.loader import parse_and_check

from models import mm_rpg_def, m_rpg_def, rt_mm_rpg_def, rt_m_rpg_def
from simulator import RPGSimulator

from assignment4 import get_actions, termination_condition


def render_tile(od: ODAPI, tile):
    if tile is None:
        return " "

    creatures_on = od.get_incoming(tile, "locatedOn")
    if len(creatures_on) > 0:
        creature = od.get_source(creatures_on[0])
        creature_type = od.get_type_name(creature)
        if creature_type == "Hero":
            return "H"
        elif creature_type == "Monster":
            return "M"

    items_on = od.get_incoming(tile, "isOn")
    if len(items_on) > 0:
        item = od.get_source(items_on[0])
        item_type = od.get_type_name(item)
        if item_type == "Key":
            return "K"
        elif item_type == "Objective":
            return "O"

    tile_type = od.get_type_name(tile)
    if tile_type == "StandardTile":
        return "."
    elif tile_type == "Trap":
        return "T"
    elif tile_type == "Door":
        return "D"
    elif tile_type == "Obstacle":
        return "X"

    return "?"

def render_tile_surrounding(od: ODAPI, tile):
    adj_links = od.get_outgoing(tile, "adjacentTo")
    m = [[None for _ in range(3)] for _ in range(3)]
    m[1][1] = tile

    for adj_link in adj_links:
        adj_tile = od.get_target(adj_link)
        direction = od.get_slot_value(adj_link, "direction")
        if direction == "N":
            m[0][1] = adj_tile
        elif direction == "S":
            m[2][1] = adj_tile
        elif direction == "E":
            m[1][2] = adj_tile
        elif direction == "W":
            m[1][0] = adj_tile

    lines = [" ".join(render_tile(od, t) for t in row) for row in m]
    width = max(len(line) for line in lines)
    border = "+" + "-" * (width + 2) + "+"

    # wrap with a box, left-justifying to uniform width
    boxed = [border]
    boxed += [f"| {line.ljust(width)} |" for line in lines]
    boxed += [border]
    return "\n".join(boxed) + "\n"

def render_text(od: ODAPI):

    hero_name, hero = od.get_all_instances("Hero")[0]
    hero_lives = od.get_slot_value(hero, "lives")
    hero_tile = od.get_target(od.get_outgoing(hero, "locatedOn")[0])


    hero_level = od.get_source(od.get_incoming(hero_tile, "hasTile")[0])
    level_name = od.get_slot_value(hero_level, "name")

    collected_items = [od.get_name(od.get_target(l)) for l in od.get_outgoing(hero, "collectedItem")]

    world_state_name, world_state = od.get_all_instances("WorldState")[0]
    collected_points = od.get_slot_value(world_state, "collected_points")

    txt = ""
    txt += f"Level: {level_name}\n"
    txt += ">------------------<\n"
    txt += f"Hero Lives: {hero_lives}\n"
    txt += "Hero Surroundings:\n"
    txt += render_tile_surrounding(od, hero_tile)

    txt += f"Collected Points: {collected_points}\n"
    txt += f"Collected Items: {', '.join(collected_items) if collected_items else 'None'}\n"
    txt += "\n"

    for monster_name, monster in od.get_all_instances("Monster"):
        monster_lives = od.get_slot_value(monster, "lives")
        txt += f"Monster '{monster_name}' "
        txt += f"Lives: {monster_lives}\n"
        txt += "Monster Surroundings:\n"
        monster_tile = od.get_target(od.get_outgoing(monster, "locatedOn")[0])
        txt += render_tile_surrounding(od, monster_tile)


    return txt

state = DevState()
scd_mm = bootstrap_scd(state)

# Static Models
rpg_mm = parse_and_check(state, mm_rpg_def, scd_mm, "MM for RPG")
rpg_m = parse_and_check(state, m_rpg_def, rpg_mm, "Model for RPG")
# Runtime Models
rt_rpg_mm = parse_and_check(state, rt_mm_rpg_def, scd_mm, "Runtime MM for RPG")
rt_rpg_m = parse_and_check(state, rt_m_rpg_def, rt_rpg_mm, "Runtime Model for RPG")

sim = RPGSimulator(
    action_generator=get_actions,
    termination_condition=termination_condition,
    renderer=render_text
)

rpg_od = ODAPI(state, rt_rpg_m, rt_rpg_mm)
sim.run(rpg_od)
