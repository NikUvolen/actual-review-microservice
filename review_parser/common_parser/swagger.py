from drf_yasg.inspectors import SwaggerAutoSchema


class ProjectSwaggerAutoSchema(SwaggerAutoSchema):
    """Group API operations by application domain instead of URL prefix."""

    def get_tags(self, operation_keys=None):
        explicit_tags = self.overrides.get('tags')
        if explicit_tags:
            return explicit_tags

        segments = [segment for segment in self.path.strip('/').split('/') if segment]
        if segments[:1] == ['api']:
            segments = segments[1:]
        if segments[:1] == ['v1']:
            segments = segments[1:]
        if not segments:
            return super().get_tags(operation_keys)

        resource = segments[0]
        if resource == 'auth':
            return ['Authentication']
        if resource == 'organization':
            return ['Organization']
        if resource == 'parsing-tasks':
            return ['Parsing']
        if resource == 'branch-providers':
            if 'parse' in segments:
                return ['Parsing']
            if 'reviews' in segments:
                return ['Reviews']
            return ['Review providers']
        if resource == 'branches':
            if 'reviews' in segments:
                return ['Reviews']
            if 'providers' in segments:
                return ['Review providers']
            return ['Branches']
        if resource == 'playlists':
            if 'videos' in segments:
                return ['Videos']
            return ['Video channels']
        if resource == 'videos':
            return ['Videos']

        return super().get_tags(operation_keys)
