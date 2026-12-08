# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Passenger agents at stations: walking networks, information equipment and boarding.

``passengers.stations`` builds a station walking network (``railwayassets.station-nav/1.0.0``) from the station
layouts already in the repository. ``passengers.sim`` moves individually tracked passengers through it. Passenger
numbers and train times are inputs (TransitOps' job); RailwayAssets supplies the station side.
"""
