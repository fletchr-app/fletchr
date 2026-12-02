"""Checklists that ship with Fletchr: a coach picks one for a new checklist, changes it and saves it as the team's own
(specs/design/checklists-and-badges.md, #202). Nothing links back here, so a change of these texts leaves teams alone.

The beginners' course follows the lessons of a club's beginners' booklet, worded freshly here. Texts go through gettext,
so a coach gets them in the language of the request."""

from django.utils.translation import gettext


def _tick(title, description=""):
    return {"title": title, "description": description, "kind": "tick", "options": []}


def _choice(title, options):
    return {"title": title, "description": "", "kind": "choice", "options": options}


def _field(title, field):
    return {"title": title, "description": "", "kind": "choice", "options": [], "field": field}


def _value(title, description=""):
    return {"title": title, "description": description, "kind": "value", "options": []}


def _section(title, items, text=""):
    return {"title": title, "text": text, "items": items}


def beginners_course():
    return {
        "key": "beginners",
        "name": gettext("Beginners' course"),
        "description": gettext("Six lessons from the first arrow until the archer may shoot on their own."),
        "sections": [
            _section(gettext("Lesson 1: Getting started"), [
                _field(gettext("Dominant eye"), "dominant_eye"),
                _field(gettext("Bow hand"), "dominant_hand"),
                _choice(gettext("Training arrow length"), ['28"', '30"', '32"', '33"']),
                _choice(gettext("Finger protection"), [gettext("Tab"), gettext("Glove")]),
                _value(gettext("Glove size")),
            ]),
            _section(gettext("Lesson 1: Safety rules"), [
                _tick(gettext("Touch another archer's equipment only when they allow it")),
                _tick(gettext("Warm up before shooting")),
                _tick(gettext("Close-fitting clothes, hair tied back, no loose cords or jewellery")),
                _tick(gettext("The shooting line")),
                _tick(gettext("The commands to start shooting and to stop and collect arrows")),
                _tick(gettext("Never draw the bow towards people or animals")),
                _tick(gettext("Nock an arrow only at the shooting line")),
                _tick(gettext("Draw only with the arrow pointing at the target, never above it")),
                _tick(gettext("Never release without an arrow (dry shot)")),
                _tick(gettext("Walk to the target, never run, and come up to it from the side")),
                _tick(gettext("One hand on the target face while pulling arrows")),
                _tick(gettext("Make sure nobody stands behind you before pulling arrows")),
                _tick(gettext("Collect the arrows that missed first")),
            ]),
            _section(gettext("Lesson 1: The shot in five steps"), [
                _tick(gettext("Stance")),
                _tick(gettext("Nocking the arrow and pre-tension")),
                _tick(gettext("Raising the bow and pre-aiming")),
                _tick(gettext("Drawing, anchoring, aiming")),
                _tick(gettext("Follow-through")),
            ]),
            _section(gettext("Lesson 2: The shot position by position"), [
                _tick(gettext("Set-up: stance, hook, grip, head"), gettext("The starting position before every shot, and where each shot ends.")),
                _tick(gettext("Pre-tension")),
                _tick(gettext("Raising the bow")),
                _tick(gettext("Full draw and anchor")),
                _tick(gettext("Aiming, expanding, release")),
                _tick(gettext("Follow-through and keeping the aim")),
                _tick(gettext("Shooting at close range with eyes closed")),
            ]),
            _section(gettext("Lesson 3: The bow"), [
                _tick(gettext("Assembling the bow")),
                _tick(gettext("Parts of the bow"), gettext("String, limbs, riser, sight, arrow rest, button")),
                _tick(gettext("Finger sling")),
                _tick(gettext("Bow weight and stabilisers")),
                _tick(gettext("String alignment")),
                _tick(gettext("Brace height")),
            ], text=gettext('Brace height when the maker gives none: 66" bow about 21 to 22.5 cm, 68" about 21.5 to 23 cm, 70" about 22 to 23.5 cm.')),
            _section(gettext("Lesson 4: Arrows and equipment"), [
                _tick(gettext("Shooting without a sight")),
                _tick(gettext("Parts of the arrow"), gettext("Point, shaft, fletching, nock")),
                _tick(gettext("Personal equipment"), gettext("Tab or glove, finger or bow sling, arm guard, chest guard, quiver, bow stringer, arrow puller, exercise band, arrow cleaning")),
                _tick(gettext("Loan equipment"), gettext("Quiver with belt, tab or glove, carbon arrows")),
                _value(gettext("Draw length")),
                _value(gettext("Arrow length")),
            ]),
            _section(gettext("Lesson 5: Tournaments"), [
                _tick(gettext("Entering a tournament")),
                _tick(gettext("Scoring")),
                _tick(gettext("Shooting half a tournament round")),
            ]),
            _section(gettext("Lesson 6: The range"), [
                _tick(gettext("Safety rules of the range")),
                _tick(gettext("Range rules of the club")),
            ]),
        ],
    }


def starters():
    """Every checklist Fletchr offers for a new checklist, in the language of the request."""
    return [beginners_course()]
