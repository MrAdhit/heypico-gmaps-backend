from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Header, Query
from fastapi.middleware.cors import CORSMiddleware

import googlemaps

from pydantic import BaseModel, Field

app = FastAPI(
    title="Google Maps Query API",
    description="A comprehensive API for querying Google Maps data including places, geocoding, directions, and location-based services. This API provides endpoints for searching places, getting location details, finding directions between points, and retrieving geographic information. Features include place search with filters, reverse geocoding, distance calculations, and location-based recommendations."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "*"
    ],
    allow_credentials=True,
    allow_methods=[
        "*",
    ],
    allow_headers=[
        "*"
    ]
)

async def gmaps_api_client(
    authorization: str = Header(..., alias="Authorization", description="Bearer token required for accessing Google Maps services. Format: 'Bearer YOUR_API_KEY'")
):
    try:
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Invalid authorization header format. Expected: 'Bearer YOUR_API_KEY'")
        
        api_key = authorization.replace("Bearer ", "")
        if not api_key:
            raise HTTPException(status_code=401, detail="API key is required")
        
        gmaps = googlemaps.Client(key=api_key)
        
        return gmaps
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid Google Maps API Provided")

class Place(BaseModel):
    name: str = Field(..., description="Name of the place")
    business_status: str | None = Field(default=None, description="Business status (OPERATIONAL, CLOSED_TEMPORARILY, CLOSED_PERMANENTLY)")
    address: str | None = Field(default=None, description="Formatted address of the place")
    opening_hours: dict | None = Field(default=None, description="Opening hours information")
    price_level: int | None = Field(default=None, ge=0, le=4, description="Price level (0-4, where 0 is free and 4 is very expensive)")
    rating: float | None = Field(default=None, ge=0, le=5, description="Average rating of the place")
    total_ratings: int | None = Field(default=None, ge=0, description="Total number of ratings")
    types: list | None = Field(default=None, description="Types of place (e.g., restaurant, store, etc.)")
    google_maps_uri: str = Field(..., description="Direct link to the place on Google Maps")

class LocateResponse(BaseModel):
    places: list[Place] = Field(..., description="List of places found matching the search criteria")

@app.get("/locate", summary="Search for places using Google Maps Places API", response_model=LocateResponse)
async def locate(
    query: Annotated[str, Query(..., description="Search query for finding places on Google Maps. This parameter is used to search for locations, businesses, or points of interest. Must be provided.")],
    location: Annotated[str, Query(..., description="Approximate location in human-readable text format (e.g., 'New York, NY', 'London, UK'). This will be geocoded in the backend to bias search results towards this location.")],
    gmaps: googlemaps.Client = Depends(gmaps_api_client),
):
    if query == "":
        raise HTTPException(status_code=400, detail="No query is provided")

    geocode = gmaps.geocode(location)
    if len(geocode) == 0:
        raise HTTPException(status_code=400, detail="Unable to geocode the provided location")

    location = geocode[0]["geometry"]["location"]
    location = ",".join([ str(location["lat"]), str(location["lng"]) ])

    places = gmaps.places(
        query,
        location=location,
    )["results"]
    if len(places) == 0:
        raise HTTPException(status_code=404, detail="No places found")
    
    place_objects = []
    for place in places:
        place_obj = Place(
            name=place.get("name"),
            business_status=place.get("business_status"),
            address=place.get("formatted_address"),
            opening_hours=place.get("opening_hours"),
            price_level=place.get("price_level"),
            rating=place.get("rating"),
            total_ratings=place.get("user_ratings_total"),
            types=place.get("types"),
            google_maps_uri=f"https://www.google.com/maps/search/?api=1&query=Google&query_place_id={place['place_id']}"
        )
        place_objects.append(place_obj)

    return LocateResponse(places=place_objects)
