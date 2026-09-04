"""C-Cube TravelOS backend — orchestration layer.

Layering (imports point downward only):

    api  ->  services (search / pricing / booking / flights / journeys / ai)
         ->  suppliers (registry + routing)
         ->  integrations.base  ->  integrations.<vendor>
         ->  core (config / logging / cache)  +  database
"""
