from app.media.tmdbv3api.tmdb import TMDb

try:
    from urllib import urlencode
except ImportError:
    from urllib.parse import urlencode


class Search(TMDb):
    _urls = {
        "companies": "/search/company",
        "collections": "/search/collection",
        "keywords": "/search/keyword",
        "movies": "/search/movie",
        "multi": "/search/multi",
        "people": "/search/person",
        "tv_shows": "/search/tv",
    }

    def companies(self, params):
        """
        Search for movies.
        :param params:
        :return:
        """
        return self._get_obj(self._call(self._urls["companies"], urlencode(params)))

    def collections(self, params):
        """
        Search for movies.
        :param params:
        :return:
        """
        return self._get_obj(self._call(self._urls["collections"], urlencode(params)))

    def keywords(self, params):
        """
        Search for movies.
        :param params:
        :return:
        """
        return self._get_obj(self._call(self._urls["keywords"], urlencode(params)))

    def identity_candidates(self, title, tv, year):
        # Keep pagination local to this request. A cached failure must not prevent a retry.
        endpoint = self._urls["tv" if tv else "movies"]
        params = {"query": title}
        if year:
            params["first_air_date_year" if tv else "primary_release_year"] = year
        result = self._call(endpoint, urlencode(params), call_cached=False)
        return self._get_obj(result), result.get("total_pages", 1) <= 1

    def movies(self, params):
        """
        Search for movies.
        :param params:
        :return:
        """
        return self._get_obj(self._call(self._urls["movies"], urlencode(params)))

    def multi(self, params):
        """
        Search for movies.
        :param params:
        :return:
        """
        return self._get_obj(self._call(self._urls["multi"], urlencode(params)))

    def people(self, params):
        """
        Search for movies.
        :param params:
        :return:
        """
        return self._get_obj(self._call(self._urls["people"], urlencode(params)))

    def tv_shows(self, params):
        """
        Search for movies.
        :param params:
        :return:
        """
        return self._get_obj(self._call(self._urls["tv_shows"], urlencode(params)))
