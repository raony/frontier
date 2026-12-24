"""Hiding: people are plain to see across an area, unless they take cover.

Someone hiding has to be noticed like a wary animal does (`elusiveness`, see `proximity`):
harder in cover and with the `stealth` skill, easily by whoever comes close. Doing anything
that takes time, moving on or raising one's voice gives them away.
"""

from __future__ import annotations

from evennia import AttributeProperty

from world.actions import Action, ActionFailed
from world.actions.seek import practise, skill_value

from . import proximity

SKILL = "stealth"
HIDE_MINUTES = 5
HIDDEN = 0.6
HIDDEN_PER_SKILL = 0.12
STILL = 0.5


class HidingMixin:
    """A creature that can take cover."""

    hidden = AttributeProperty(default=False, category="proximity")

    @property
    def elusiveness(self) -> float:
        return min(0.96, HIDDEN + HIDDEN_PER_SKILL * skill_value(self, SKILL)) if self.hidden else 0.0

    @property
    def concealment(self) -> float:
        return super().concealment * (STILL if self.hidden else 1.0)

    def come_out(self, quiet: bool = False) -> None:
        if not self.hidden:
            return
        self.hidden = False
        if not quiet and self.location:
            self.msg("You come out of hiding.")
            self.location.msg_contents("$You() $conj(come) out of hiding.", from_obj=self, exclude=(self,))

    def at_action_start(self, action) -> None:
        super().at_action_start(action)
        if not isinstance(action, Hide):
            self.come_out()

    def at_post_move(self, source_location, move_type="move", **kwargs):
        self.come_out(quiet=True)
        super().at_post_move(source_location, move_type=move_type, **kwargs)

    def at_say(self, message, *args, **kwargs):
        self.come_out()
        super().at_say(message, *args, **kwargs)

    def die(self):
        self.come_out(quiet=True)
        super().die()


class Hide(Action):
    """Slip away from whoever is near and lie low."""

    noun = "looking for cover"
    strenuous = False
    concealment = 0.6

    def at_begin(self) -> float:
        actor = self.actor
        if not proximity.uses_spots(actor.location):
            raise ActionFailed("There is nowhere to hide here.")
        if actor.hidden:
            raise ActionFailed("You are hiding already.")
        if getattr(actor, "mount", None):
            raise ActionFailed("You can't hide on horseback.")
        return HIDE_MINUTES * 60

    def at_step(self) -> None:
        actor = self.actor
        proximity.step_away(actor)
        practise(actor, SKILL, 3 * HIDE_MINUTES)
        actor.hidden = True
        for viewer in proximity.watchers(actor):
            if proximity.can_look(viewer) and proximity.notices(viewer, actor):
                proximity.catch_sight_of(viewer, actor)
                viewer.msg(f"You see {actor.get_display_name(viewer, command_narration=True)} take cover.")
            else:
                proximity.lose_sight_of(viewer, actor)
        actor.msg("You lie low, out of sight.")
        return None
