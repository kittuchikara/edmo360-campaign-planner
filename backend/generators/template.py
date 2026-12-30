from backend.generators.base import TextGenerator


class TemplateGenerator(TextGenerator):

    def generate_ad(self, brief, channel):

        title = brief.event_title
        program = brief.program
        audience = brief.audience
        event_type = brief.event_type

        date = brief.event_date.strftime(
            "%B %d, %Y"
        )

        time = brief.event_time

        templates = {

            "Meta Ads": {

                "headline":
                    f"Explore Your Future with {program}",

                "body":
                    f"Interested in {program}? "
                    f"Join our {event_type}, "
                    f"{title}, on {date} at {time}. "
                    f"Designed for {audience}. "
                    f"Discover program information "
                    f"and take your next step.",

                "cta": "Register Now"
            },

            "LinkedIn Ads": {

                "headline":
                    f"Take the Next Step in Your Career",

                "body":
                    f"Are you exploring professional "
                    f"growth through {program}? "
                    f"Join {title} on {date} "
                    f"at {time}. "
                    f"Learn about the program and "
                    f"explore your educational options.",

                "cta": "Reserve Your Spot"
            },

            "Google Search": {

                "headline":
                    f"Explore {program}",

                "body":
                    f"Join our {event_type} on "
                    f"{date}. Learn about "
                    f"{program} and register today.",

                "cta": "Register Today"
            },

            "Retargeting": {

                "headline":
                    f"Still Exploring {program}?",

                "body":
                    f"Take another look at your "
                    f"educational options. "
                    f"Join {title} on {date} "
                    f"at {time} to learn more "
                    f"about {program}.",

                "cta": "Complete Registration"
            },

            "Email": {

                "subject":
                    f"Invitation: {title}",

                "headline":
                    f"You Are Invited to {title}",

                "body":
                    f"Hello,\n\n"
                    f"We invite you to attend "
                    f"{title}, an upcoming "
                    f"{event_type} for "
                    f"{audience}.\n\n"
                    f"Program: {program}\n"
                    f"Date: {date}\n"
                    f"Time: {time}\n\n"
                    f"Join us to learn more about "
                    f"the program and explore "
                    f"your educational options.\n\n"
                    f"Register to attend.\n\n"
                    f"Regards,\n"
                    f"University Admissions Team",

                "cta": "Register for the Event"
            }
        }

        if channel not in templates:

            raise ValueError(
                f"Unsupported channel: {channel}"
            )

        return {
            "channel": channel,
            **templates[channel]
        }


    def generate_landing_page(self, brief):

        date = brief.event_date.strftime(
            "%B %d, %Y"
        )

        return {

            "headline": brief.event_title,

            "subheadline":
                f"Discover opportunities with "
                f"{brief.program}",

            "description":
                f"Join our upcoming "
                f"{brief.event_type} designed "
                f"for {brief.audience}. "
                f"Explore {brief.program} and "
                f"learn more about your "
                f"educational options.",

            "event_details": {

                "event_type": brief.event_type,

                "program": brief.program,

                "date": date,

                "time": brief.event_time,

                "audience": brief.audience
            },

            "highlights": [

                f"Learn about {brief.program}",

                "Explore educational opportunities",

                "Discover possible next steps",

                "Find information about the program"
            ],

            "cta": "Register Now"
        }


    def generate_registration_form(self, brief):

        return {

            "title":
                f"Register for {brief.event_title}",

            "description":
                f"Complete this form to register "
                f"for our {brief.event_type}.",

            "fields": [

                {
                    "name": "full_name",
                    "label": "Full Name",
                    "type": "text",
                    "required": True
                },

                {
                    "name": "email",
                    "label": "Email Address",
                    "type": "email",
                    "required": True
                },

                {
                    "name": "program",
                    "label": "Program of Interest",
                    "type": "select",
                    "options": [brief.program],
                    "required": True
                },

                {
                    "name": "phone",
                    "label": "Phone Number",
                    "type": "tel",
                    "required": False
                },

                {
                    "name": "marketing_consent",
                    "label":
                        "I agree to receive future "
                        "marketing communications.",
                    "type": "checkbox",
                    "required": False,
                    "default": False
                }
            ],

            "submit_button": "Register Now",

            "success_message":
                f"Thank you for registering for "
                f"{brief.event_title}!"
        }