"""
Object

The Object is the class for general items in the game world.

Use the ObjectParent class to implement common features for *all* entities
with a location in the game world (like Characters, Rooms, Exits).

"""

from evennia.objects.objects import DefaultObject
from evennia import AttributeProperty
from world.utils import _INFLECT, is_pair, is_plural, measure_of, number_word
from world.equipment.equipment import WearableMixin
from world.equipment.holding import HoldableMixin
from world.physical.volume import VolumeMixin
from world.physical.weight import WeightMixin
from world.living.food import FoodMixin
from world.physical.container import ContainerMixin
from world.geography import proximity


class ObjectParent:
    """
    This is a mixin that can be used to override *all* entities inheriting at
    some distance from DefaultObject (Objects, Exits, Characters and Rooms).

    Just add any method that exists on `DefaultObject` to this class. If one
    of the derived classes has itself defined that same hook already, that will
    take precedence.

    """

    conspicuous = True

    def access(self, accessing_obj, access_type="read", default=False, no_superuser_bypass=False, **kwargs):
        """Things out of sight (a small item lying apart in a wide area) can't be seen or found."""
        if access_type in ("view", "search") and not proximity.can_see(accessing_obj, self):
            return False
        return super().access(
            accessing_obj, access_type=access_type, default=default, no_superuser_bypass=no_superuser_bypass, **kwargs
        )

    def get_display_name(self, looker=None, **kwargs):
        """Name, then weight indicator, then state suffixes like '(right hand)'.

        Systems contribute through `get_display_weight` and `get_display_states`
        instead of overriding this method. Command narration shows the bare name;
        `hide_states` keeps the weight indicator but drops the suffixes;
        `hide_position` drops only where it is held or worn.
        """
        name = super().get_display_name(looker, **kwargs)
        if kwargs.get("command_narration"):
            return name
        weight = self.get_display_weight(looker, **kwargs)
        states = ""
        if not kwargs.get("hide_states"):
            states = "".join(f" ({state})" for state in self.get_display_states(looker, **kwargs))
        return f"{name}{f' {weight}' if weight else ''}{states}"

    def get_numbered_name(self, count, looker, **kwargs):
        """Inflect the bare name ('two sticks'), then add the weight and state suffixes."""
        if kwargs.get("command_narration"):
            return super().get_numbered_name(count, looker, **kwargs)
        kwargs.pop("key", None)
        bare = self.get_display_name(looker, **{**kwargs, "command_narration": True})
        full = self.get_display_name(looker, **kwargs)
        suffix = full[len(bare):] if full.startswith(bare) else ""
        if getattr(self, "counted", False):
            names = (bare, bare)
        elif measure_of(self):
            number = number_word(count)
            names = (f"a {measure_of(self)} of {bare}", f"{number} {measure_of(self)}s of {bare}")
        elif is_pair(self):
            number = "a" if count == 1 else _INFLECT.number_to_words(count, threshold=12)
            names = (f"a pair of {bare}", f"{number} pairs of {bare}")
        elif is_plural(self):
            number = _INFLECT.number_to_words(count, threshold=12)
            names = (f"some {bare}", f"{number} heaps of {bare}")
        else:
            names = super().get_numbered_name(count, looker, key=bare, **{k: v for k, v in kwargs.items() if k != "return_string"})
        singular, plural = (f"{name}{suffix}" for name in names)
        if kwargs.get("return_string"):
            return singular if count == 1 else plural
        return singular, plural

    def get_display_weight(self, looker, **kwargs) -> str:
        return ""

    def get_display_states(self, looker, **kwargs) -> list[str]:
        return []

    def quiet_search(self, *args, **kwargs):
        """Search for an object in the object's location.

        Args:
            search_key: The key of the object to search for.
        """
        result = self.search(*args, quiet=True, **kwargs)
        return result[0] if result else None


class Object(WeightMixin, VolumeMixin, ObjectParent, DefaultObject):
    """
    This is the root Object typeclass, representing all entities that
    have an actual presence in-game. DefaultObjects generally have a
    location. They can also be manipulated and looked at. Game
    entities you define should inherit from DefaultObject at some distance.

    It is recommended to create children of this class using the
    `evennia.create_object()` function rather than to initialize the class
    directly - this will both set things up and efficiently save the object
    without `obj.save()` having to be called explicitly.

    Note: Check the autodocs for complete class members, this may not always
    be up-to date.

    * Base properties defined/available on all Objects

     key (string) - name of object
     name (string)- same as key
     dbref (int, read-only) - unique #id-number. Also "id" can be used.
     date_created (string) - time stamp of object creation

     account (Account) - controlling account (if any, only set together with
                       sessid below)
     sessid (int, read-only) - session id (if any, only set together with
                       account above). Use `sessions` handler to get the
                       Sessions directly.
     location (Object) - current location. Is None if this is a room
     home (Object) - safety start-location
     has_account (bool, read-only)- will only return *connected* accounts
     contents (list, read only) - returns all objects inside this object
     exits (list of Objects, read-only) - returns all exits from this
                       object, if any
     destination (Object) - only set if this object is an exit.
     is_superuser (bool, read-only) - True/False if this user is a superuser
     is_connected (bool, read-only) - True if this object is associated with
                            an Account with any connected sessions.
     has_account (bool, read-only) - True is this object has an associated account.
     is_superuser (bool, read-only): True if this object has an account and that
                        account is a superuser.

    * Handlers available

     aliases - alias-handler: use aliases.add/remove/get() to use.
     permissions - permission-handler: use permissions.add/remove() to
                   add/remove new perms.
     locks - lock-handler: use locks.add() to add new lock strings
     scripts - script-handler. Add new scripts to object with scripts.add()
     cmdset - cmdset-handler. Use cmdset.add() to add new cmdsets to object
     nicks - nick-handler. New nicks with nicks.add().
     sessions - sessions-handler. Get Sessions connected to this
                object with sessions.get()
     attributes - attribute-handler. Use attributes.add/remove/get.
     db - attribute-handler: Shortcut for attribute-handler. Store/retrieve
            database attributes using self.db.myattr=val, val=self.db.myattr
     ndb - non-persistent attribute handler: same as db but does not create
            a database entry when storing data

    * Helper methods (see src.objects.objects.py for full headers)

     get_search_query_replacement(searchdata, **kwargs)
     get_search_direct_match(searchdata, **kwargs)
     get_search_candidates(searchdata, **kwargs)
     get_search_result(searchdata, attribute_name=None, typeclass=None,
                       candidates=None, exact=False, use_dbref=None, tags=None, **kwargs)
     get_stacked_result(results, **kwargs)
     handle_search_results(searchdata, results, **kwargs)
     search(searchdata, global_search=False, use_nicks=True, typeclass=None,
            location=None, attribute_name=None, quiet=False, exact=False,
            candidates=None, use_locks=True, nofound_string=None,
            multimatch_string=None, use_dbref=None, tags=None, stacked=0)
     search_account(searchdata, quiet=False)
     execute_cmd(raw_string, session=None, **kwargs))
     msg(text=None, from_obj=None, session=None, options=None, **kwargs)
     for_contents(func, exclude=None, **kwargs)
     msg_contents(message, exclude=None, from_obj=None, mapping=None,
                  raise_funcparse_errors=False, **kwargs)
     move_to(destination, quiet=False, emit_to_obj=None, use_destination=True)
     clear_contents()
     create(key, account, caller, method, **kwargs)
     copy(new_key=None)
     at_object_post_copy(new_obj, **kwargs)
     delete()
     is_typeclass(typeclass, exact=False)
     swap_typeclass(new_typeclass, clean_attributes=False, no_default=True)
     access(accessing_obj, access_type='read', default=False,
            no_superuser_bypass=False, **kwargs)
     filter_visible(obj_list, looker, **kwargs)
     get_default_lockstring()
     get_cmdsets(caller, current, **kwargs)
     check_permstring(permstring)
     get_cmdset_providers()
     get_display_name(looker=None, **kwargs)
     get_extra_display_name_info(looker=None, **kwargs)
     get_numbered_name(count, looker, **kwargs)
     get_display_header(looker, **kwargs)
     get_display_desc(looker, **kwargs)
     get_display_exits(looker, **kwargs)
     get_display_characters(looker, **kwargs)
     get_display_things(looker, **kwargs)
     get_display_footer(looker, **kwargs)
     format_appearance(appearance, looker, **kwargs)
     return_apperance(looker, **kwargs)

    * Hooks (these are class methods, so args should start with self):

     basetype_setup()     - only called once, used for behind-the-scenes
                            setup. Normally not modified.
     basetype_posthook_setup() - customization in basetype, after the object
                            has been created; Normally not modified.

     at_object_creation() - only called once, when object is first created.
                            Object customizations go here.
     at_object_delete() - called just before deleting an object. If returning
                            False, deletion is aborted. Note that all objects
                            inside a deleted object are automatically moved
                            to their <home>, they don't need to be removed here.

     at_init()            - called whenever typeclass is cached from memory,
                            at least once every server restart/reload
     at_first_save()
     at_cmdset_get(**kwargs) - this is called just before the command handler
                            requests a cmdset from this object. The kwargs are
                            not normally used unless the cmdset is created
                            dynamically (see e.g. Exits).
     at_pre_puppet(account)- (account-controlled objects only) called just
                            before puppeting
     at_post_puppet()     - (account-controlled objects only) called just
                            after completing connection account<->object
     at_pre_unpuppet()    - (account-controlled objects only) called just
                            before un-puppeting
     at_post_unpuppet(account) - (account-controlled objects only) called just
                            after disconnecting account<->object link
     at_server_reload()   - called before server is reloaded
     at_server_shutdown() - called just before server is fully shut down

     at_access(result, accessing_obj, access_type) - called with the result
                            of a lock access check on this object. Return value
                            does not affect check result.

     at_pre_move(destination)             - called just before moving object
                        to the destination. If returns False, move is cancelled.
     announce_move_from(destination)         - called in old location, just
                        before move, if obj.move_to() has quiet=False
     announce_move_to(source_location)       - called in new location, just
                        after move, if obj.move_to() has quiet=False
     at_post_move(source_location)          - always called after a move has
                        been successfully performed.
     at_pre_object_leave(leaving_object, destination, **kwargs)
     at_object_leave(obj, target_location, move_type="move", **kwargs)
     at_object_leave(obj, target_location)   - called when an object leaves
                        this object in any fashion
     at_pre_object_receive(obj, source_location)
     at_object_receive(obj, source_location, move_type="move", **kwargs) - called when this object receives
                        another object
     at_post_move(source_location, move_type="move", **kwargs)

     at_traverse(traversing_object, target_location, **kwargs) - (exit-objects only)
                              handles all moving across the exit, including
                              calling the other exit hooks. Use super() to retain
                              the default functionality.
     at_post_traverse(traversing_object, source_location) - (exit-objects only)
                              called just after a traversal has happened.
     at_failed_traverse(traversing_object)      - (exit-objects only) called if
                       traversal fails and property err_traverse is not defined.

     at_msg_receive(self, msg, from_obj=None, **kwargs) - called when a message
                             (via self.msg()) is sent to this obj.
                             If returns false, aborts send.
     at_msg_send(self, msg, to_obj=None, **kwargs) - called when this objects
                             sends a message to someone via self.msg().

     return_appearance(looker) - describes this object. Used by "look"
                                 command by default
     at_desc(looker=None)      - called by 'look' whenever the
                                 appearance is requested.
     at_pre_get(getter, **kwargs)
     at_get(getter)            - called after object has been picked up.
                                 Does not stop pickup.
     at_pre_give(giver, getter, **kwargs)
     at_give(giver, getter, **kwargs)
     at_pre_drop(dropper, **kwargs)
     at_drop(dropper, **kwargs)          - called when this object has been dropped.
     at_pre_say(speaker, message, **kwargs)
     at_say(message, msg_self=None, msg_location=None, receivers=None, msg_receivers=None, **kwargs)

     at_look(target, **kwargs)
     at_desc(looker=None)

    """

    default_weight = 100
    default_volume = 250


class Item(HoldableMixin, Object):
    """Base class for all items: small things, seen across a wide area only by whoever
    is right by them (see world.geography.proximity). `stackable` ones of a kind are carried
    together in the hands (`typeclasses.stacks`)."""

    conspicuous = False
    stackable = False

    def at_post_move(self, source_location, move_type="move", **kwargs):
        super().at_post_move(source_location, move_type=move_type, **kwargs)
        settle_after_loss(source_location)

    def delete(self):
        location = self.location
        deleted = super().delete()
        settle_after_loss(location)
        return deleted


def settle_after_loss(place) -> None:
    """A stack or a bundle something was taken from sorts itself out."""
    settle = getattr(place, "settle", None)
    if settle is not None:
        settle()


class Food(FoodMixin, Item):
    """Base class for all food items."""

    stackable = True

    @property
    def measure(self) -> str:
        """Meat comes in pieces."""
        return "piece" if self.food.kind.meat and not self.tags.has("plural", category="grammar") else ""


class WearableItem(WearableMixin, Item):
    """Something worn. Set `wear_location` (head, body, waist, legs, hands, feet, ...)."""


class HeadItem(WearableItem):
    """A hat or hood."""

    wear_location = AttributeProperty(default="head", category="equipment")
    insulation = AttributeProperty(default=0.6, category="equipment")


class FeetItem(WearableItem):
    """Boots or shoes."""

    pair = True
    wear_location = AttributeProperty(default="feet", category="equipment")
    insulation = AttributeProperty(default=0.8, category="equipment")


class HandsItem(WearableItem):
    """Gloves or mittens."""

    pair = True
    wear_location = AttributeProperty(default="hands", category="equipment")
    insulation = AttributeProperty(default=0.8, category="equipment")


class Shirt(WearableItem):
    """Worn next to the skin on the torso and arms."""

    default_weight = 200
    default_volume = 400
    holds_sweat = 0.6
    wear_location = AttributeProperty(default="upper body", category="equipment")
    wear_layer = AttributeProperty(default="base", category="equipment")
    insulation = AttributeProperty(default=0.3, category="equipment")


class Sweater(WearableItem):
    """A warm middle layer: wool, knitted or felted."""

    default_weight = 600
    default_volume = 1500
    wear_location = AttributeProperty(default="upper body", category="equipment")
    kept_when_wet = 0.65
    holds_sweat = 1.1
    wear_layer = AttributeProperty(default="mid", category="equipment")
    insulation = AttributeProperty(default=0.9, category="equipment")


class Coat(WearableItem):
    """The outer layer: a coat, a parka or a cloak."""

    default_weight = 1800
    default_volume = 4000
    kept_when_wet = 0.5
    repels = 0.4
    holds_sweat = 1.4
    wear_location = AttributeProperty(default="upper body", category="equipment")
    insulation = AttributeProperty(default=1.6, category="equipment")


class ContainerItem(ContainerMixin, Item):
    """A container carried in hand: a sack."""

    default_volume = 300
    container_volume = AttributeProperty(default=20000)
    container_weight_limit = AttributeProperty(default=10000)


class Backpack(ContainerMixin, WearableItem):
    default_weight = 800
    default_volume = 1000
    wear_location = AttributeProperty(default="back", category="equipment")
    container_volume = AttributeProperty(default=25000)
    container_weight_limit = AttributeProperty(default=15000)


class Saddlebags(ContainerMixin, WearableItem):
    """Worn on the back of a horse (or, awkwardly, a person)."""

    pair = True
    default_weight = 2000
    default_volume = 2000
    wear_location = AttributeProperty(default="back", category="equipment")
    container_volume = AttributeProperty(default=60000)
    container_weight_limit = AttributeProperty(default=40000)


class Belt(ContainerMixin, WearableItem):
    """Worn at the waist; things made to hang from it (a waterskin, a pouch, a sheath)
    are attached to it and stay at hand."""

    default_weight = 300
    default_volume = 300
    attaches_only = True
    wear_location = AttributeProperty(default="waist", category="equipment")
    wear_layer = AttributeProperty(default="outer", category="equipment")
    container_volume = AttributeProperty(default=6000)
    container_weight_limit = AttributeProperty(default=5000)

    def can_hold_item(self, item) -> bool:
        return is_attachable(item) and super().can_hold_item(item)


def is_attachable(item) -> bool:
    return item.tags.has("attachable", category="equipment")


class BeltPouch(ContainerMixin, WearableItem):
    """Worn at the waist on its own, or attached to a belt."""

    default_volume = 100
    wear_location = AttributeProperty(default="waist", category="equipment")
    container_volume = AttributeProperty(default=1000)
    container_weight_limit = AttributeProperty(default=1000)

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("attachable", category="equipment")


class Trousers(ContainerMixin, WearableItem):
    """Worn on the legs; the pockets hold a couple of small things."""

    pair = True
    default_weight = 500
    default_volume = 600
    wear_location = AttributeProperty(default="legs", category="equipment")
    wear_layer = AttributeProperty(default="mid", category="equipment")
    insulation = AttributeProperty(default=0.6, category="equipment")
    container_volume = AttributeProperty(default=400)
    container_weight_limit = AttributeProperty(default=500)
