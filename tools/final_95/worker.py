"""V11 scientific worker with the additional accepted-dataset authorization gate."""
import sys


def main(request_path):
    from tools.expanded_v11 import campaign_authorization
    from .authorization import authorize

    previous = campaign_authorization.authorize
    campaign_authorization.authorize = authorize
    try:
        from tools.expanded_v11.execution_worker import main as original
        return original(request_path)
    finally:
        campaign_authorization.authorize = previous


if __name__ == "__main__":
    main(sys.argv[1])
